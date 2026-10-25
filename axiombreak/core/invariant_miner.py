from typing import List
from axiombreak.core.ast_analyzer import ChangedFunction
from axiombreak.core.truth_table import CandidateInvariant


class InvariantMiner:
    """Extracts candidate properties to test from a changed function's AST."""

    def mine_invariants(self, changed_fn: ChangedFunction) -> List[CandidateInvariant]:
        invariants: List[CandidateInvariant] = []
        fn_name = changed_fn.name
        file_path = changed_fn.file_path
        sig = changed_fn.head_sig or changed_fn.base_sig

        if not sig:
            return invariants

        args = [a for a in sig.args if a.name not in ("self", "cls")]

        for arg in args:
            invariants.append(
                CandidateInvariant(
                    invariant_id=f"{fn_name}_null_{arg.name}",
                    target_function=fn_name,
                    target_file=file_path,
                    category="null_safety",
                    description=f"Check behavior when '{arg.name}' is None.",
                    hypothesis_code=f"# None check for {arg.name}",
                    confidence=0.85,
                )
            )

        for arg in args:
            invariants.append(
                CandidateInvariant(
                    invariant_id=f"{fn_name}_empty_boundary_{arg.name}",
                    target_function=fn_name,
                    target_file=file_path,
                    category="boundary",
                    description=f"Edge values (empty seq, 0, negative) for '{arg.name}'.",
                    hypothesis_code=f"# Boundary check for {arg.name}",
                    confidence=0.90,
                )
            )

        if any("INDEX_SLICE" in f or "BOUNDARY" in f for f in changed_fn.critical_risk_flags):
            invariants.append(
                CandidateInvariant(
                    invariant_id=f"{fn_name}_slice_boundary",
                    target_function=fn_name,
                    target_file=file_path,
                    category="off_by_one",
                    description="Slice/pagination boundaries (empty, single item, exact page size).",
                    hypothesis_code="# Slice bounds check",
                    confidence=0.95,
                )
            )

        if sig.return_annotation or (
            changed_fn.base_sig and changed_fn.base_sig.return_annotation
        ):
            expected = sig.return_annotation or changed_fn.base_sig.return_annotation
            invariants.append(
                CandidateInvariant(
                    invariant_id=f"{fn_name}_contract_ret_type",
                    target_function=fn_name,
                    target_file=file_path,
                    category="type_contract",
                    description=f"Return type stays consistent with declared ({expected}).",
                    hypothesis_code=f"# Return type check ({expected})",
                    confidence=0.80,
                )
            )

        invariants.append(
            CandidateInvariant(
                invariant_id=f"{fn_name}_idempotency",
                target_function=fn_name,
                target_file=file_path,
                category="idempotency",
                description="Repeated calls with the same input return the same output.",
                hypothesis_code="# fn(x) == fn(x)",
                confidence=0.75,
            )
        )

        return invariants
