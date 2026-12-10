#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local-only helper: convert a pptx to PDF via PowerPoint COM (pywin32).
Test-only; not part of the submission bundle."""
import sys

import win32com.client


def main(pptx, outdir):
    import os
    pdf = os.path.join(outdir,
                       os.path.splitext(os.path.basename(pptx))[0] + ".pdf")
    app = win32com.client.Dispatch("PowerPoint.Application")
    deck = app.Presentations.Open(os.path.abspath(pptx), ReadOnly=True,
                                  WithWindow=False)
    try:
        deck.SaveAs(os.path.abspath(pdf), 32)  # ppSaveAsPDF
    finally:
        deck.Close()
        app.Quit()
    print(pdf)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
