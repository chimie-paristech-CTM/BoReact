python -m PyInstaller --name BoReact --onedir --console --noconfirm `
  --icon=BoReact/ui/icons/app.ico `
  --add-data "BoReact/ui/icons;BoReact/ui/icons" `
  --collect-data rdkit `
  (Resolve-Path "BoReact/ui/main_window.py")