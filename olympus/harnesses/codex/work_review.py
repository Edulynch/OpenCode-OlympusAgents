"""Post-proposal review for the bounded, offline arithmetic exercise only."""

import ast
from dataclasses import dataclass

from .changes import WorkError, materialize
from .kovan import digest
from .work_result import encode
from .work_session import require


def signature(data):
    """Accept one small, side-effect-free integer expression. Never evaluate model text here."""
    require(type(data) is bytes and len(data) <= 1024 and data.isascii() and b"#" not in data,
            "Only a small ASCII function can enter this exercise.")
    try:
        tree = ast.parse(data.decode("ascii"))
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise WorkError("Invalid candidate function.") from exc
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef))
    fn = tree.body[0]
    args = fn.args
    require(not (fn.decorator_list or fn.returns or getattr(fn, "type_params", ())
                 or args.defaults or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg)
            and len(fn.body) == 1 and isinstance(fn.body[0], ast.Return)
            and fn.body[0].value is not None and all(a.annotation is None for a in args.args))
    names = tuple(a.arg for a in args.args)
    require(1 <= len(names) <= 4 and len(set(names)) == len(names))
    for count, node in enumerate(ast.walk(fn.body[0].value), 1):
        require(count <= 48 and (
            isinstance(node, (ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Load))
            or isinstance(node, ast.Name) and node.id in names
            or isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value <= 1000
        ), "The proposed function exceeds the allowed arithmetic operations.")
    return fn.name, names


@dataclass(frozen=True)
class Review:
    patch: bytes
    outputs: tuple
    approval_id: str

    @classmethod
    def from_call(cls, session, updated, binding):
        """Tie the host's decision to the original in-flight call, not a supplied file hash."""
        receipt = session.receipt
        call, delivered = session.calls[receipt.worker, receipt.call]
        require(delivered is None and call[:2] == ("olympus", "propose") and set(call[2]) == {"edits"})
        patch, files = materialize(session.sources, call[2]["edits"])
        require(patch == session.patch and files == updated and len(files) == 1
                and list(files) == session.changed and digest(patch) == receipt.sha256)
        name, data = next(iter(files.items()))
        source = session.sources[name]
        require(source.mode == "edit" and signature(data) == signature(source.encode(source.text)),
                "Keep the original function signature.")
        outputs = ((name, digest(data)),)
        return cls(patch, outputs, digest(encode([binding, receipt.sha256, outputs])))
