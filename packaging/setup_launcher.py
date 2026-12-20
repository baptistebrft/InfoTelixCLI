"""Point d'entrée du programme d'installation, utilisé par PyInstaller."""
import sys

from infotelix_setup.wizard import main

sys.exit(main())
