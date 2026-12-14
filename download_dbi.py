#!/usr/bin/env python3
"""
Descarga COMPRAS_ESTADO.DBI desde FTP NeuralSoft.

Uso:
  python3 scripts/download_dbi.py          # descargar DBI
  python3 scripts/download_dbi.py --test     # probar conexión
  python3 scripts/download_dbi.py --list     # listar archivos remotos
  python3 scripts/download_dbi.py --upload archivo.txt  # subir archivo
"""

import argparse
import logging
import sys

from ftp_client import descargar_dbi, listar_remoto, subir_archivo, test_conexion

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
)


def main():
    parser = argparse.ArgumentParser(description="FTP ANHSA — NeuralSoft")
    parser.add_argument("--test", action="store_true", help="Probar conexión FTP")
    parser.add_argument("--list", action="store_true", help="Listar archivos remotos")
    parser.add_argument("--upload", metavar="ARCHIVO", help="Subir archivo al FTP")
    args = parser.parse_args()

    if args.test:
        ok, msg = test_conexion()
        print(f"{'OK' if ok else 'ERROR'}: {msg}")
        sys.exit(0 if ok else 1)

    if args.list:
        try:
            files = listar_remoto()
            print(f"Archivos en directorio remoto ({len(files)}):")
            for f in sorted(files):
                print(f"  {f}")
            sys.exit(0)
        except Exception as e:
            print(f"ERROR: {e}")
            sys.exit(1)

    if args.upload:
        sys.exit(subir_archivo(args.upload))

    sys.exit(descargar_dbi())


if __name__ == "__main__":
    main()
