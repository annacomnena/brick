# -*- coding: utf-8 -*-
"""
Operations Sub-package

This __init__.py file dynamically discovers and registers all available operations
(commands) from the .py files in this directory.
"""
import os
import importlib
import traceback

# The dictionary that will hold the registered commands.
# Key: command name (string), Value: execute function from the module.
COMMAND_MAP = {}



def register_operations():
    """
    Scans the operations directory, imports each operation module,
    and registers its 'execute' function in the COMMAND_MAP.
    """
    current_dir = os.path.dirname(__file__)
    
    for filename in os.listdir(current_dir):
        if filename.endswith('.py') and not filename.startswith('_'):
            # Derive the command name and module path
            command_name = filename[:-3] # e.g., "connect"
            module_path = f".{command_name}" # e.g., ".connect"
            
            try:
                # Dynamically import the module
                # The package is '.operations' relative to the caller of this function
                operation_module = importlib.import_module(module_path, package=__package__)
                
                # Get the 'execute' function from the module
                if hasattr(operation_module, 'execute'):
                    COMMAND_MAP[command_name] = operation_module.execute
                    print(f"[OP REGISTRY] Registered operation: '{command_name}'")
                else:
                    print(f"[OP REGISTRY WARN] Module '{command_name}' does not have an 'execute' function.")
            
            except Exception as e:
                print(f"[OP REGISTRY ERROR] Failed to load operation '{command_name}':")
                traceback.print_exc()

# Automatically register all operations when the package is imported.
register_operations()