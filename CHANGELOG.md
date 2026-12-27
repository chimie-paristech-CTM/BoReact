# Changelog

## v1.0.4
- Added a macOS app for Apple Silicon alongside the Windows x64 executable.
- Added direct downloads for both platforms to the README.
- Fixed caching bugs that affected input variables and parameter settings when reopening or switching datasets. BoReact now remembers each workbook’s selected columns, parameter types, bounds, and value selections separately.
- Moved downloaded models to per-user storage. Existing models may download again on first use.

The macOS app is not notarized. Gatekeeper may block it on first launch.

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
