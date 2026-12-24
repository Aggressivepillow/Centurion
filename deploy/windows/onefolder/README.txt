Centurion (one-folder Windows build)

Start:      double-click "Start Centurion.cmd"
            If Windows says it protected your PC, click "More info", then "Run anyway". Windows says
            this because the app is not publisher-signed.
            The first start adds a "Centurion" shortcut with the helmet icon here and on your
            Desktop. Use either one from then on.
Update:     double-click "Update Centurion.cmd" (or Maintenance > Check for updates in the app)
Roll back:  double-click "Roll back Centurion.cmd" to return to the previous build

Install:    in the app, Maintenance > Install on this PC. It copies Centurion to your Windows
            account, adds Start menu and Desktop shortcuts and an entry in Installed apps, and
            moves your data to Documents\Centurion Data (not if Documents is synced by OneDrive).
            After that you can delete this folder.

Until you install, keep this whole folder together. Your encrypted vault is stored separately
and is never touched by updates, rollback or uninstall.

The first start checks for the free Microsoft Visual C++ Redistributable (x64). If it is
missing, Centurion offers to download it directly from Microsoft, checks Microsoft's
signature and installs it (Windows asks for permission once). No account is needed.

Updates come only from the public GitHub Releases of Aggressivepillow/Centurion.
Each update is checked (size, SHA-256, every file), self-tested on fictional data, and
only then switched on. Builds are not publisher-signed. This is a personal pilot, not a
finished product; external actions stay paused until you choose otherwise.
