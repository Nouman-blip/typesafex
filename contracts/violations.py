from typing import Any, Optional


class Violation:
    """
    --handle contract enforcement violations
    """

    def __init__(self,
                 func: str,
                 reason: str,
                 location: str,
                 arg_name: Optional[str] = None,
                 arg_val: Any = None,
                 condition: str = "",
                 args: Any = (),
                 kwargs: Any = None) -> None:
        """
        capture violation 
        """
        self.func = func
        self.arg_name = arg_name
        self.arg_val = arg_val
        self.condition = condition
        self.reason = reason
        self.location = location
        self.args = args
        self.kwargs = kwargs if kwargs is not None else {}

    def __str__(self) -> str:
        return (f"[Violation] in {self.func} at {self.location}, {self.condition} "
                f"and with arg's name and value {self.arg_name}, {self.arg_val} "
                f"with args {self.args} and kwargs {self.kwargs} {self.reason}")

    def __repr__(self) -> str:
        return (f"Violation(func={self.func!r}, location={self.location!r}, "
                f"arg_name={self.arg_name!r}, reason={self.reason!r})")
