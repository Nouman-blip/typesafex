from typing import (Callable, Any, List, Dict, Optional, Union, Tuple, Set, FrozenSet, TypeVar, get_origin, get_args )
import inspect
import types

class TypeChecker:
    """
    -validate the function args
    -validate the return 
    """
    @staticmethod
    def _valid_type(value:Any, expected_type: type) -> bool:
        """
        Validate any type even advance type hints e.g List,Dict, Tuple,Optional,Union
        Args:
          value: Any value could be str, list,dict,tuple,set
          expected_type: type of expected value
        return:
            bool: True or False
        """

        # an annotation of `None` means the value must be None
        if expected_type is None:
            return value is None

        origin = get_origin(expected_type)  # origin will None if expected is class type otherwise typing.Union etc.
        args = get_args(expected_type)  # args will () empty if expected type is class type other wise of typing  args(<'class',str>,...)
        
        #handle Any
        if expected_type is Any:
            return True

        # handle TypeVar (e.g. T): accept anything that satisfies its bound/constraints
        if isinstance(expected_type, TypeVar):
            if expected_type.__constraints__:
                return any(TypeChecker._valid_type(value, c) for c in expected_type.__constraints__)
            if expected_type.__bound__ is not None:
                return TypeChecker._valid_type(value, expected_type.__bound__)
            return True

        # treat PEP 604 unions (int | None) the same as typing.Union
        if origin is types.UnionType:
            origin = Union

        # handle Optional[X] which is Union[X,NoneType]
        if origin is Union and type(None) in args:
            # extract non none args
            non_none_args = [arg for arg in args if arg is not type(None)]
            # aceept None or any of the non-none-args
            if value is None:
                return True
            return any(TypeChecker._valid_type(value, arg) for arg in non_none_args)
        
        # handle Union[X,Y,..]
        if origin is Union:
            return any(TypeChecker._valid_type(value, arg) for arg in args)
        
        # handle List[X]
        if origin in (list, List):
            if not isinstance(value, list):
                return False
            if not args:
                return True
            return all(TypeChecker._valid_type(item, args[0]) for item in value)
        
        #handle Dict[K,V]
        if origin in (dict, Dict):
            if not isinstance(value, dict):
                return False
            if not args:
                return True
            key_type, val_type=args    
            return all(TypeChecker._valid_type(k, key_type) and TypeChecker._valid_type(v, val_type) for k, v in value.items())  #e.g: {"say":['opps',4]}
        
        # handle Set[X] / FrozenSet[X]
        if origin in (set, Set, frozenset, FrozenSet):
            if not isinstance(value, origin):
                return False
            if not args:
                return True
            return all(TypeChecker._valid_type(item, args[0]) for item in value)
            
        # handle Tuple[T1,T2,...]
        if origin in (tuple, Tuple):
            if not isinstance(value, tuple):
                return False
            if not args:
                return True
            # handle variable length Tuple[T1,...]
            if len(args) == 2 and args[1] is Ellipsis:
                # varaible but same type could be any length of variable like Tupel[int,...] (1,2,4,8,.,.,.)
                return all(TypeChecker._valid_type(item, args[0]) for item in value)
            # empty tuple: Tuple[()]
            if args == ((),):
                return len(value) == 0
            # fixed length 
            if len(args) != len(value):
                return False
            return all(TypeChecker._valid_type(item,type_) for item, type_ in zip(value,args) )
        
        # handle custom generic classes or fallback
        if origin is not None:
            """
            # for custom generic classes, fallback to isinstance _valid on origin
            e.g:
            generic classes are parameterized by one or more types using TypeVar and Generic to use any type without
            any duplicate code and also ensure type safety constraints.
            like e.g 
            T=TypeVar('T')
            class Box(Generic(T)):
             PASS
             function(a:Box[int])
            """
            try:
                return isinstance(value, origin)
            except TypeError:
                return True
        
        # handle base class: expected type is class/type means if origin is None
        try:
            return isinstance(value, expected_type)
        except TypeError:
            # sometime expected type is not a class.
            return True



    @staticmethod
    def validate_args(func: Callable, *args: Any, **kwargs: Any) -> Dict[str, List[Any]]:
        """
        Validate the arguments of a call against the function's annotations.
        return:
            {arg_name: [value, reason]} for every argument with the wrong type
        """
        bound = inspect.signature(func).bind(*args, **kwargs)
        annotations = func.__annotations__
        violations = {}
        for name, value in bound.arguments.items():
            if name in annotations and name != 'return':
                expected = annotations[name]
                if not TypeChecker._valid_type(value, expected):
                    reason = f"Argument '{name}' must be of type '{expected}', but got '{type(value)}'"
                    violations[name] = [value, reason]
        return violations

    @staticmethod
    def validate_return(func: Callable, result: Any) -> Dict[str, List[Any]]:
        """
        Validate a return value against the function's return annotation
        (skipped when there is no return annotation).
        return:
            {'return': [result, reason]} if it has the wrong type, else {}
        """
        expected = inspect.signature(func).return_annotation
        if expected is inspect.Signature.empty or TypeChecker._valid_type(result, expected):
            return {}
        reason = f"Return type mismatch: expected {expected}, got {type(result)}"
        return {'return': [result, reason]}

    @staticmethod
    def validate_func_types_and_return(func:Callable,*args:Any,result:Any,**kwargs:Any)->Dict[str, List[Any]]:
        """
        using the inspect signature tool to validate the args of a function
        Args:
           func: function to _valid its argument 
           *args: positional arguments of the function
           result: the value the function returned
           **kwargs: keyword arguments of the function
        
        return: 
            violtations: {name: [value, reason]} for this function
        """
        violations = TypeChecker.validate_return(func, result)
        violations.update(TypeChecker.validate_args(func, *args, **kwargs))
        return violations
