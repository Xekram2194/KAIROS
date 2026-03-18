# Kairos Automatización v2

## Uso rápido
1. Copia tus 7 archivos CSV en la carpeta `input` con estos nombres exactos:
   - 1 AccionesTerapeuticas.csv
   - 2 Productos.csv
   - 3 Laboratorios.csv
   - 4 Lineas.csv
   - 5 Presentaciones.csv
   - 6 Precios.csv
   - 7 AccionesTerapeuticasProductos.csv
2. Haz doble clic en `ejecutar_kairos.bat`
3. Revisa:
   - `output/` para CSV limpios
   - `sql/` para SQL listo
   - `logs/` para resúmenes y errores

## Mejoras incluidas
- Limpieza automática de acentos dañados
- Conversión segura de vacíos a NULL
- `IMPUESTO` por defecto en `0.00`
- `CODIGOBARRAS` vacío se convierte en `0`
- Validación de relaciones con Productos
- SQL por bloques de 1000 filas
- Corrección de nombres de columnas de Presentaciones:
  - `kairo_pro_presentacion_facfra`
  - `kairo_pro_presentacion_dscto`
  - `kairo_pro_presentacion_codbar`
- Archivado automático de corridas previas
- Reportes en TXT, CSV y JSON
