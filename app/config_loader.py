import json
import os


# Default model config if anything goes wrong
DEFAULT_MODEL_CONFIG = {
    "version": "default",
    "description": "Fallback traffic controller config",
    "alpha_fairness": 0.3,
    "min_green": 4.0,
    "max_green": 10.0,
    "queue_threshold": 5
}


def _project_root():
    """
    Returns the project root assuming this file is in app/.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, ".."))


def load_model_config():
    """
    Load the current production model config.

    1. Read registry/production_model.txt  -> model file name
    2. Open models/<that-file>.json       -> model config

    If anything fails, return DEFAULT_MODEL_CONFIG.
    """
    try:
        root = _project_root()
        registry_file = os.path.join(root, "registry", "production_model.txt")
        models_dir = os.path.join(root, "models")

        # Which model is in production?
        with open(registry_file, "r") as f:
            model_file_name = f.read().strip()

        model_path = os.path.join(models_dir, model_file_name)

        with open(model_path, "r") as f:
            cfg = json.load(f)

        # merge with defaults to avoid KeyError
        merged = DEFAULT_MODEL_CONFIG.copy()
        merged.update(cfg)
        return merged

    except Exception as e:
        # For debugging in terminal
        print("[config_loader] Failed to load model config, using default:", e)
        return DEFAULT_MODEL_CONFIG.copy()
