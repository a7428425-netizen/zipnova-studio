# ZipNova Studio

A Python desktop application for compressing files and folders and optimizing PDF books. A local HTML/CSS/JavaScript interface connects to the Python engine through pywebview.

## Run from source
On Windows with Python 3.11 or 3.12, create and activate a virtual environment, then run:
```sh
python -m pip install -r requirements.txt
python main.py
```

`core/` contains the compression and analysis logic, `ui/` the interface, and `tests/` the test suite. This repository distributes source, not built executables.
