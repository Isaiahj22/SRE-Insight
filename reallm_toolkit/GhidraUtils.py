from ghidra.app.decompiler import DecompInterface
from ghidra.program.model.symbol import SourceType
from ghidra.program.model.pcode import HighFunctionDBUtil
import re


def selected_function(program, address):
    if program is None or address is None:
        raise RuntimeError('Open a binary and click inside a function first.')
    function = program.getFunctionManager().getFunctionContaining(address)
    if function is None:
        raise RuntimeError('No function at the current address.')
    return function


def decompile(program, function, monitor):
    interface = DecompInterface()
    try:
        if not interface.openProgram(program):
            raise RuntimeError('Could not open program in decompiler.')
        result = interface.decompileFunction(function, 30, monitor)
        if not result.decompileCompleted() or result.getDecompiledFunction() is None:
            raise RuntimeError(str(result.getErrorMessage()))
        return interface, result, str(result.getDecompiledFunction().getC())
    except Exception:
        interface.dispose()
        raise


def transaction(program, description, action):
    tx = program.startTransaction(description)
    ok = False
    try:
        action()
        ok = True
    finally:
        program.endTransaction(tx, ok)


def valid_name(name):
    return isinstance(name, str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,63}', name) is not None
