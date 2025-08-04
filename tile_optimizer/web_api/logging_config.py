import logging
import logging.config
import json
import os

def setup_logging(default_path='logging.json', default_level=logging.INFO, env_key='LOG_LEVEL'):
    """
    Setup logging configuration
    """
    path = default_path
    value = os.getenv(env_key, None)
    if value:
        level = logging.getLevelName(value.upper())
        if isinstance(level, int):
            default_level = level

    if os.path.exists(path):
        with open(path, 'rt') as f:
            try:
                config = json.load(f)
                logging.config.dictConfig(config)
            except json.JSONDecodeError:
                logging.basicConfig(level=default_level)
                logging.warning(f"Error decoding {path}. Using basic config.")
    else:
        logging.basicConfig(level=default_level)
        logging.info("logging.json not found. Using basic config.")
