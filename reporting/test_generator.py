from typing import Any, Optional
import re
import warnings


class TestGenerator:
    """
    -- Test-stub genertor in order to any type of failed conditions like
       -type-mismatch
       -Pre-condition fail
       -Post-condition fail
    """
    __test__ = False  # not a pytest test class

    def __init__(self, func_name: str,arg_name:Optional[str],arg_val:Any, location: str, condition:str) -> None:
        self.func_name = func_name
        self.arg_name=arg_name
        self.arg_val=repr(arg_val)
        self.location = location
        condition = condition or ""
        if arg_name:
            # use a function replacement so backslashes in repr() are kept literally
            condition = re.sub(rf"\b{re.escape(str(arg_name))}\b", lambda _m: self.arg_val, condition)
        self.condition = condition
    
    @staticmethod
    def _is_expression(text: str) -> bool:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                compile(text, "<condition>", "eval")
            return bool(text.strip())
        except SyntaxError:
            return False

    def __str__(self) -> str:
        if self._is_expression(self.condition):
            check = f"   assert {self.condition}\n"
        else:
            # not a Python expression (e.g. "type mismatch"): leave a TODO that still parses
            check = f"   # {self.condition}\n   assert False, 'TODO: write the expected behaviour'\n"
        test_stub = (f"\n#[Test Suggestion]\ndef test_{self.func_name}_{self.location}():\n"
                     f"   result={self.func_name}({self.arg_val})\n{check}")
        return test_stub
        