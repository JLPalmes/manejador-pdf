# Manejador de PDF

Aplicación de escritorio de **Juan Luis Palmés Martín** para organizar páginas de PDF en Windows y macOS. El trabajo se realiza en el equipo.

1. Arrastra un PDF desde el Explorador de archivos o Finder a la ventana, o pulsa **Abrir PDF**. Si hay cambios pendientes, la aplicación te pregunta antes de sustituir el documento. Haz doble clic en una miniatura para ampliarla.
2. Selecciona páginas mediante Ctrl en Windows, Cmd en macOS o Mayús para un intervalo. Arrástralas hasta que el separador azul señale el hueco deseado. Las flechas del teclado mueven la selección y la mantienen activa. **Mover a…** permite indicar una posición exacta. **Girar 90°** gira las páginas seleccionadas hacia la derecha.
3. Para insertar otro PDF, haz clic en un hueco entre las miniaturas y pulsa **Insertar PDF…**. El separador azul marca dónde se añadirá. También puedes marcar el inicio o el final. Si no has marcado un hueco, la aplicación te pide la posición.
4. Pulsa **Guardar PDF…** para crear el documento editado. **Deshacer** y **Rehacer** están disponibles durante la edición.

La exportación conserva el contenido de página, incluido el texto seleccionable. Los marcadores, los formularios interactivos y los enlaces internos pueden perder funcionalidad. La aplicación requiere PDF sin cifrar. La exportación de un PDF firmado invalida su firma digital.

## Instaladores

Descarga el instalador desde [GitHub Releases](https://github.com/JLPalmes/manejador-pdf/releases).

- **Windows x64:** ejecuta el instalador `.exe`.
- **Mac con Apple Silicon:** abre el `.dmg` y arrastra la aplicación a **Aplicaciones**.

El instalador de Windows carece de firma Authenticode y la aplicación para macOS carece de notarización de Apple. El sistema puede mostrar un aviso al abrirlos.

## Licencia

Copyright © 2026 Juan Luis Palmés Martín. El código de Manejador de PDF se distribuye bajo [GNU AGPL versión 3](LICENSE). Los [avisos de terceros](THIRD-PARTY-NOTICES.md) identifican las licencias y el código fuente de las dependencias incluidas.
