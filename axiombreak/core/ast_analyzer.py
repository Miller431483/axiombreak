import ast
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple


@dataclass
class ArgumentSpec:
    name: str
    annotation: Optional[str] = None
    has_default: bool = False
    default_repr: Optional[str] = None


@dataclass
class FunctionSignature:
    name: str
    qualname: str
    args: List[ArgumentSpec] = field(default_factory=list)
    return_annotation: Optional[str] = None
    docstring: Optional[str] = None
    start_line: int = 0
    end_line: int = 0
    source_snippet: str = ""
    raises: List[str] = field(default_factory=list)
    has_type_hints: bool = False
    ast_dump: str = ""
    has_subscript: bool = False


@dataclass
class ChangedFunction:
    name: str
    file_path: str
    change_type: str  # "MODIFIED", "ADDED", "DELETED"
    base_sig: Optional[FunctionSignature] = None
    head_sig: Optional[FunctionSignature] = None
    ast_diff_summary: List[str] = field(default_factory=list)
    critical_risk_flags: List[str] = field(default_factory=list)


def _safe_unparse(node: Optional[ast.AST]) -> Optional[str]:
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


class FunctionExtractor(ast.NodeVisitor):
    """Walks an AST and pulls out function/method definitions."""

    def __init__(self, source_code: str):
        self.source_code = source_code
        self.lines = source_code.splitlines()
        self.functions: Dict[str, FunctionSignature] = {}
        self.scope_stack: List[str] = []

    def _get_snippet(self, node: ast.FunctionDef) -> str:
        try:
            start = getattr(node, "lineno", 1) - 1
            end = getattr(node, "end_lineno", len(self.lines))
            return "\n".join(self.lines[start:end])
        except Exception:
            return ""

    def visit_ClassDef(self, node: ast.ClassDef):
        self.scope_stack.append(node.name)
        self.generic_visit(node)
        self.scope_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._record_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._record_function(node)
        self.generic_visit(node)

    def _record_function(self, node: Any):
        name = node.name
        qualname = ".".join(self.scope_stack + [name])

        args_spec: List[ArgumentSpec] = []
        num_defaults = len(node.args.defaults)
        offset = len(node.args.args) - num_defaults

        for idx, arg in enumerate(node.args.args):
            arg_name = arg.arg
            ann = _safe_unparse(arg.annotation)
            has_default = idx >= offset
            default_repr = None
            if has_default:
                default_node = node.args.defaults[idx - offset]
                default_repr = _safe_unparse(default_node)

            args_spec.append(
                ArgumentSpec(
                    name=arg_name,
                    annotation=ann,
                    has_default=has_default,
                    default_repr=default_repr,
                )
            )

        raises_types: List[str] = []
        has_sub = False
        for sub in ast.walk(node):
            if isinstance(sub, ast.Raise) and sub.exc:
                if isinstance(sub.exc, ast.Name):
                    raises_types.append(sub.exc.id)
                elif isinstance(sub.exc, ast.Call) and isinstance(sub.exc.func, ast.Name):
                    raises_types.append(sub.exc.func.id)
            if isinstance(sub, ast.Subscript):
                has_sub = True

        doc = ast.get_docstring(node)
        ret_ann = _safe_unparse(node.returns)
        snippet = self._get_snippet(node)

        try:
            dump = ast.dump(node)
        except Exception:
            dump = ""

        has_hints = any(a.annotation is not None for a in args_spec) or (ret_ann is not None)

        self.functions[qualname] = FunctionSignature(
            name=name,
            qualname=qualname,
            args=args_spec,
            return_annotation=ret_ann,
            docstring=doc,
            start_line=getattr(node, "lineno", 0),
            end_line=getattr(node, "end_lineno", 0),
            source_snippet=snippet,
            raises=sorted(set(raises_types)),
            has_type_hints=has_hints,
            ast_dump=dump,
            has_subscript=has_sub,
        )


def parse_module_functions(source_code: str) -> Dict[str, FunctionSignature]:
    """Parse Python source and return a dict of qualname -> FunctionSignature."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        return {}
    extractor = FunctionExtractor(source_code)
    extractor.visit(tree)
    return extractor.functions


def _detect_structural_differences(
    base_sig: FunctionSignature, head_sig: FunctionSignature
) -> Tuple[List[str], List[str]]:
    diff_summaries: List[str] = []
    risk_flags: List[str] = []

    base_args = [a.name for a in base_sig.args]
    head_args = [a.name for a in head_sig.args]
    if base_args != head_args:
        diff_summaries.append(f"Parameters changed: {base_args} -> {head_args}")
        risk_flags.append("SIGNATURE_MUTATION")

    if base_sig.return_annotation != head_sig.return_annotation:
        diff_summaries.append(
            f"Return type changed: {base_sig.return_annotation} -> {head_sig.return_annotation}"
        )
        risk_flags.append("RETURN_TYPE_DRIFT")

    new_raises = set(head_sig.raises) - set(base_sig.raises)
    removed_raises = set(base_sig.raises) - set(head_sig.raises)
    if new_raises:
        diff_summaries.append(f"New explicit exceptions: {sorted(new_raises)}")
        risk_flags.append("EXCEPTION_INTRODUCTION")
    if removed_raises:
        diff_summaries.append(f"Removed exceptions: {sorted(removed_raises)}")

    if base_sig.ast_dump != head_sig.ast_dump:
        diff_summaries.append("Function body modified")
        base_body = base_sig.source_snippet
        head_body = head_sig.source_snippet

        if any(op in head_body and op not in base_body for op in ["<=", ">=", "==", "!="]):
            risk_flags.append("BOUNDARY_CONDITION_ALTERED")
        if ("None" in head_body) != ("None" in base_body):
            risk_flags.append("NULLABILITY_MUTATION")
        if base_sig.has_subscript or head_sig.has_subscript:
            risk_flags.append("INDEX_SLICE_MUTATION")

    return diff_summaries, risk_flags


def analyze_ast_differential(
    base_code: str, head_code: str, file_path: str = "module.py"
) -> List[ChangedFunction]:
    """Compare two versions of a file and return all functions that changed."""
    base_funcs = parse_module_functions(base_code)
    head_funcs = parse_module_functions(head_code)

    results: List[ChangedFunction] = []

    for qualname, head_sig in head_funcs.items():
        if qualname in base_funcs:
            base_sig = base_funcs[qualname]
            if base_sig.ast_dump != head_sig.ast_dump:
                summaries, risks = _detect_structural_differences(base_sig, head_sig)
                results.append(
                    ChangedFunction(
                        name=qualname,
                        file_path=file_path,
                        change_type="MODIFIED",
                        base_sig=base_sig,
                        head_sig=head_sig,
                        ast_diff_summary=summaries,
                        critical_risk_flags=risks,
                    )
                )
        else:
            results.append(
                ChangedFunction(
                    name=qualname,
                    file_path=file_path,
                    change_type="ADDED",
                    base_sig=None,
                    head_sig=head_sig,
                    ast_diff_summary=["New function added"],
                    critical_risk_flags=["NEW_API_EXPOSURE"],
                )
            )

    for qualname, base_sig in base_funcs.items():
        if qualname not in head_funcs:
            results.append(
                ChangedFunction(
                    name=qualname,
                    file_path=file_path,
                    change_type="DELETED",
                    base_sig=base_sig,
                    head_sig=None,
                    ast_diff_summary=["Function removed"],
                    critical_risk_flags=["BREAKING_REMOVAL"],
                )
            )

    return results
