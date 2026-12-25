# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Jose Miguel Hernandez
"""The filed text of Family Code sections 4055, 4061 and 4062 is what docs/sources/README.md says.

Each file's sha256 is pinned, and each .txt is rebuilt from its .xml, so neither can be edited alone.
"""

import hashlib
import html
import re
import unittest
from pathlib import Path

SOURCES = Path(__file__).resolve().parent.parent / "docs" / "sources"
XML_PATH = SOURCES / "fc4055.xml"
TXT_PATH = SOURCES / "fc4055.txt"
XML_SHA256 = "63803b8acd6555bc395704bec61ebcbc1a8b7556e0a2a783e12e2f0253e8a463"
TXT_SHA256 = "aa644b4255702ff9f542648a835da29cd26da468d7a2748f62153870cde9b998"


def sha256_of(path):
    with open(str(path), "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def convert(xml_path):
    """The conversion the fetch used: closing </p> to a line break, tags removed,
    entities decoded, spaces around line breaks trimmed."""
    t = xml_path.read_text(encoding="utf-8")
    t = re.sub(r"</p>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"[ \t]*\n[ \t]*", "\n", html.unescape(t))
    return t


class SourcesTests(unittest.TestCase):
    def test_xml_hash(self):
        self.assertEqual(sha256_of(XML_PATH), XML_SHA256)

    def test_txt_hash(self):
        self.assertEqual(sha256_of(TXT_PATH), TXT_SHA256)

    def test_txt_has_52_lines(self):
        with open(str(TXT_PATH), "rb") as handle:
            data = handle.read()
        self.assertEqual(data.count(b"\n"), 52)

    def test_txt_is_the_conversion_of_the_xml(self):
        with open(str(TXT_PATH), "rb") as handle:
            txt = handle.read()
        self.assertEqual(txt, convert(XML_PATH).encode("utf-8"))


# Sections 4061 and 4062, which the additional-child-support section builds on.
SECTION_HASHES = {
    "fc4061": {
        "xml": "443f3671108fdeece78465bfb7ef3c6bf491ed8d10b3725e580d49faeda3a56a",
        "txt": "df2c6cbafc688c86987bbb44639356bf215e752626b862cc704a9221101bf2ad",
    },
    "fc4062": {
        "xml": "5040d4045b0d0e334b984d4ce2e5ab98e6d335b21763c2db07124e2edbbbc355",
        "txt": "689fd81466a045404e94e935bbfa8e1bd0a2a31b38a86e965851d7d5c1c10fbb",
    },
}


class SectionsFourThousandSixtyOneAndTwoTests(unittest.TestCase):
    def test_fc4061_xml_hash(self):
        self.assertEqual(sha256_of(SOURCES / "fc4061.xml"), SECTION_HASHES["fc4061"]["xml"])

    def test_fc4061_txt_hash(self):
        self.assertEqual(sha256_of(SOURCES / "fc4061.txt"), SECTION_HASHES["fc4061"]["txt"])

    def test_fc4062_xml_hash(self):
        self.assertEqual(sha256_of(SOURCES / "fc4062.xml"), SECTION_HASHES["fc4062"]["xml"])

    def test_fc4062_txt_hash(self):
        self.assertEqual(sha256_of(SOURCES / "fc4062.txt"), SECTION_HASHES["fc4062"]["txt"])

    def test_fc4061_txt_is_the_conversion_of_the_xml(self):
        with open(str(SOURCES / "fc4061.txt"), "rb") as handle:
            txt = handle.read()
        self.assertEqual(txt, convert(SOURCES / "fc4061.xml").encode("utf-8"))

    def test_fc4062_txt_is_the_conversion_of_the_xml(self):
        with open(str(SOURCES / "fc4062.txt"), "rb") as handle:
            txt = handle.read()
        self.assertEqual(txt, convert(SOURCES / "fc4062.xml").encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
