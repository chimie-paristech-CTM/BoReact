# Changelog

## v1.0.5
### 🚀 New Features
- Multi-objective optimization now uses experiments with partial target measurements. For example, a measured yield still trains the yield model when selectivity is blank.
- BoReact checks each target separately and combines low-data and transfer-learning warnings into one prompt.
- The coverage map and parameter importance chart use experiments measured for the selected target. Hover over the Pareto chart title to see complete and partial experiment counts.

### 🐛 Bug Fixes
- The observed Pareto front includes only fully measured experiments. Hover details and experiment numbers stay aligned when rows are skipped.
- Transfer learning now counts each usable experiment once.

### 📦 Notes
- Fill in all selected parameters and at least one target per experiment. Leave unmeasured targets blank. A zero counts as a measurement.
- Each target needs at least one measurement for Bayesian optimization. The default qLogNEHVI also needs one fully measured row. Use qLogNParEGO if no row has every target measured.
- The macOS app is not notarized. Gatekeeper may block it on first launch.

## v1.0.4
### 🚀 New Features
- Added a macOS app for Apple Silicon alongside the Windows x64 executable.
- Added direct downloads for both platforms to the README.

### 🐛 Bug Fixes
- Fixed caching bugs that affected input variables and parameter settings when reopening or switching datasets. BoReact now remembers each workbook’s selected columns, parameter types, bounds, and value selections separately.

### 📦 Notes
- Moved downloaded models to per-user storage. Existing models may download again on first use.
- The macOS app is not notarized. Gatekeeper may block it on first launch.

## v1.0.3
### 🚀 New Features
- Added full support for transfer learning workflows.
- Non-canonical SMILES strings are now automatically converted to their canonical form internally.

### 🐛 Bug Fixes
- Added comprehensive data validation when loading Excel files.
- Fixed issues with display settings persistence in the user interface.

### 📦 Notes
- Built with Python 3.13 and PyInstaller.

## v1.0.2
### 🚀 New Features
- Added support for user-selectable acquisition functions.

### 🐛 Bug Fixes
- N/A

### 📦 Notes
- Built with Python 3.13 and PyInstaller.

## v1.0.1
### 🚀 New Features
- Four molecular encoders now available: T5, Mordred, CheMeleon, ChemBERTa.
- Placeholder panel for upcoming acquisition function selection and meta-transfer learning.

### 🐛 Bug Fixes
- N/A

### 📦 Notes
- Built with Python 3.13 and PyInstaller.
