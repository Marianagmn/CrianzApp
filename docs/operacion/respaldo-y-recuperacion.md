# Respaldo y recuperación de PostgreSQL

En el operador autorizado, preparar `PGHOST`, `PGPORT`, `PGDATABASE`,
`PGUSER` y credenciales mediante el gestor de secretos. Usar el cliente
PostgreSQL 16 y un destino privado. Las claves pública de cifrado y privada
de firma se identifican con sus huellas completas en
`CRIANZAPP_BACKUP_DESTINATARIO` y `CRIANZAPP_BACKUP_FIRMANTE`.

```sh
bash scripts/operacion/respaldar.sh /ruta/privada/respaldo-nuevo
```

El script produce el archivo cifrado, la suma SHA-256 y su firma
separada. `pg_dump` entrega el archivo por flujo a GnuPG. Custodiar la
clave de descifrado por separado y registrar acceso. Revisar la
periodicidad de copias, retención y RPO objetivo con la investigadora.
El volumen de recursos editoriales requiere su propio respaldo protegido.

## Ensayo de restauración

Preparar una instancia PostgreSQL aislada. Crear los roles esperados y una
base vacía `crianzapp_prueba_<sufijo>` con el comentario
`crianzapp: base desechable de pruebas`. Configurar `PGDATABASE` con esa
base. Restaurar con el dueño de esquema designado para conservar permisos
y la autoridad de las funciones de cada migración.

```sh
bash scripts/operacion/restaurar_prueba.sh /ruta/privada/respaldo
```

La restauración verifica firma y firmante autorizado, suma de integridad,
descifrado y marca del destino. Se aplica en una transacción. Verificar
`alembic_version`, recuentos o marcas de verificación y privilegios
efectivos antes de considerar la recuperación. La sustitución de una base
real requiere autorización operativa y un plan separado.

## Medición local del 2 de diciembre de 2026

PostgreSQL 16, esquema Alembic 0017 y datos sintéticos. Se verificó la
conservación de permisos, incluido INSERT de auditoría y la exclusión de
lectura sobre envíos de boosters. Una copia alterada fue rechazada antes
de restaurar. La base de origen conservó ambas marcas del ensayo.

- **RPO observado: 2,679 s**, diferencia entre la última marca restaurada
  y la marca escrita después del respaldo.
- **RTO observado: 3,194 s**, desde la invocación hasta terminar la
  restauración y verificar esquema, fila y permisos.

Los tiempos describen el ensayo de laboratorio. Faltan objetivos, tamaños
y condiciones operativas del entorno real.

## Copia conjunta del esquema y los archivos

Usar el entorno virtual del proyecto, PostgreSQL 16 y un destino privado nuevo.
El comando mantiene un bloqueo compartido sobre la tabla de metadatos durante
la copia. Eso permite que `pg_dump` lea el esquema y evita nuevas entradas
editoriales hasta que terminen ambas copias. Los archivos incluidos se verifican
contra sus tamaños y hashes. El manifiesto firmado vincula la base y el volumen.

```sh
python scripts/operacion/respaldo_integral.py respaldo /custodia/copia-nueva /volumen/editorial
python scripts/operacion/respaldo_integral.py restauracion /custodia/copia-nueva /ensayo/volumen-nuevo
```

El segundo comando exige una base vacía y marcada como desechable. Comprueba
el cifrado y firma de ambos componentes antes de aplicar la base y verifica
que el volumen restaurado corresponde a sus metadatos. Publica el directorio
de archivos después de comprobarlo. Si la validación final falla, conservar
la copia y desechar exclusivamente el destino de laboratorio marcado.

En el segundo ensayo local se subió un PNG por la API editorial, se copió
Alembic 0021 y después se subió un segundo recurso. La restauración conservó
la primera fila, su archivo y el hash, el permiso de auditoría y la exclusión de
lectura del booster. Una copia alterada fue rechazada antes de tocar el destino.
El **RPO observado fue 0,640 s** y el **RTO observado fue 1,134 s** en esta muestra.
El ensayo usa llaves efímeras y datos sintéticos. La frecuencia, custodia y
objetivos operativos requieren aprobación.
