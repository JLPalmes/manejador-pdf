# Componentes de terceros

Las bibliotecas distribuidas con Manejador de PDF mantienen sus propias licencias. Los instaladores incluyen los avisos que acompañan a los paquetes y las copias de las licencias GNU GPL v3 y GNU LGPL v3.

| Componente | Licencia de distribución | Código fuente |
|---|---|---|
| Qt 6.11.2, incluido Qt PDF | LGPL v3 y licencias de sus componentes de terceros | [Código fuente de Qt 6.11.2](https://download.qt.io/archive/qt/6.11/6.11.2/single/) y [avisos de terceros de Qt](https://doc.qt.io/qt-6/licenses-used-in-qt.html) |
| PySide6 y Shiboken6 6.11.2 | LGPL v3 | [Código fuente de Qt for Python 6.11.2](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.11.2) |
| pypdf 6.21.2 | BSD de 3 cláusulas | [Código fuente de pypdf 6.21.2](https://github.com/py-pdf/pypdf/tree/6.21.2) |
| CPython 3.14 | Licencia PSF y avisos incluidos con Python | [Código fuente de CPython](https://www.python.org/downloads/source/) |
| Cargador de PyInstaller 6.22.3 | GPL con excepción para distribuir los ejecutables generados | [Código fuente de PyInstaller 6.22.3](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3) |

Qt y sus enlaces de Python se distribuyen sin modificaciones, en bibliotecas y módulos separados del ejecutable. El usuario puede reemplazarlos por versiones compatibles y depurar las modificaciones que realice en esos componentes conforme a la LGPL.
