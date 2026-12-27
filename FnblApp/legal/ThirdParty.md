# Third-party software

FNBL itself is under the MIT License. It uses the following work of others, unchanged. Many thanks to all of them!

The complete license texts are in the folder of this file, `FnblApp/legal`.

## Part of FNBL

| Name | Used for | License | Text |
|---|---|---|---|
| [Lucide](https://lucide.dev) | Icons in the window, partly derived from [Feather](https://feathericons.com) | ISC and MIT | Lucide.txt |

## Libraries

They are not part of the FNBL package. `pip` downloads them from their authors when FNBL is installed.

| Name | Used for | License |
|---|---|---|
| [pyside6-essentials](https://pyside.org), shiboken6 | Qt, the user interface | LGPL-3.0 |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) | Reading PDF files, contains [PDFium](https://pdfium.googlesource.com/pdfium/) | BSD-3-Clause and Apache-2.0 |
| [ollama](https://github.com/ollama/ollama-python) | Access to the LLM | MIT |
| [tika](https://github.com/chrismattmann/tika-python) | Access to Apache Tika | Apache-2.0 |

These libraries need the following ones:

| Name | License |
|---|---|
| [annotated-types](https://github.com/annotated-types/annotated-types) | MIT |
| [anyio](https://github.com/agronholm/anyio) | MIT |
| [beautifulsoup4](https://www.crummy.com/software/BeautifulSoup/) | MIT |
| [certifi](https://github.com/certifi/python-certifi) | MPL-2.0 |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | MIT |
| [h11](https://github.com/python-hyper/h11) | MIT |
| [httpcore](https://github.com/encode/httpcore) | BSD-3-Clause |
| [httpx](https://github.com/encode/httpx) | BSD-3-Clause |
| [idna](https://github.com/kjd/idna) | BSD-3-Clause |
| [pydantic](https://github.com/pydantic/pydantic), pydantic-core | MIT |
| [requests](https://github.com/psf/requests) | Apache-2.0 |
| [soupsieve](https://github.com/facelessuser/soupsieve) | MIT |
| [typing-extensions](https://github.com/python/typing_extensions) | PSF-2.0 |
| [typing-inspection](https://github.com/pydantic/typing-inspection) | MIT |
| [urllib3](https://github.com/urllib3/urllib3) | MIT |

The texts are in `Libraries.txt`, those for Qt in `LGPL-3.0.txt` and `GPL-3.0.txt`.

## Qt and the LGPL

FNBL uses Qt and PySide under the GNU Lesser General Public License, version 3. They are separate libraries which you may
replace by your own version. The source code is available from the
[Qt Project](https://download.qt.io/official_releases/QtForPython/) and its [repository](https://code.qt.io/cgit/pyside/pyside-setup.git/).
Qt contains [code of others](https://doc.qt.io/qt-6/licenses-used-in-qt.html) as well.

## Separate programs

FNBL works together with these programs, but does not contain them:

| Name | How it gets to your computer | License |
|---|---|---|
| [Python](https://www.python.org) | Installed by you | PSF-2.0 |
| [Ollama](https://ollama.com) | Installed by you | MIT |
| LLM | Downloaded by you with Ollama | See the page of the model |
| [Apache Tika](https://tika.apache.org) | Downloaded by FNBL when it reads the first Office document | Apache-2.0 |
| Java | Installed by you, only needed for Tika | See your distribution of Java |
