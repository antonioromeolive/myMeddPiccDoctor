# romlib.ini changelog

SemVer: MAJOR = a name of `__all__` removed or changed incompatibly (or a file written that older versions cannot
read), MINOR = something added, PATCH = a fix with the same interface. The interface is `API.txt`.

## 1.0.0 (2026-11-04)
- First versioned release, taken out of myLocalChat: `IniLines`, `Dialect`, `PROPERTIES`, `MODELS`, `read_file`,
  `write_file`, `update_file` (was `rom_ini_lines`), `RomProperties` (was `RomProperties.py`).
- `RomProperties` is configured by a subclass: `FORMAT_LABEL`, `CURRENT_FORMAT`, `DEFAULT_FILE`. The first
  construction needs a file (its argument or `DEFAULT_FILE`).
