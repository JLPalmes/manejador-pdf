# Manejador de PDF

Aplicación de escritorio de **Juan Luis Palmés Martín** para organizar páginas de PDF en Windows y macOS. El trabajo se realiza en el equipo.

1. Pulsa **Abrir PDF** para desplegar las páginas en miniatura. Haz doble clic en una miniatura para ampliarla.
2. Selecciona páginas mediante Ctrl en Windows, Cmd en macOS o Mayús para un intervalo. Arrastra la selección para reordenarla o usa **Mover a…** para elegir la posición final.
3. Usa **Eliminar**, los botones de giro o **Insertar PDF…**. En la inserción, la posición 1 coloca el archivo al principio y la última posición lo añade al final.
4. Pulsa **Guardar PDF…** para crear el documento editado. **Deshacer** y **Rehacer** están disponibles durante la edición.

La exportación conserva el contenido de página, incluido el texto seleccionable. Los marcadores, los formularios interactivos y los enlaces internos pueden perder funcionalidad. La aplicación requiere PDF sin cifrar. La exportación de un PDF firmado invalida su firma digital.

## Instaladores

Cada compilación de la pestaña **Actions** empaqueta un instalador Windows x64 `.exe` y un disco `.dmg` para Mac con Apple Silicon. Los instaladores se generan sin certificados de distribución y macOS puede requerir autorización en Gatekeeper.
