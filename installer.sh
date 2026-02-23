python -m PyInstaller --name BoReact --onefile --console --noconfirm `
  --icon=BoReact/ui/icons/app.ico `
  --add-data "BoReact/ui/icons;BoReact/ui/icons" `
  (Resolve-Path "BoReact/ui/main_window.py")