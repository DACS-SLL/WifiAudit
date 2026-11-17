# EP2 · Descubrimiento de redes autorizadas

## Alcance

El módulo ejecuta una enumeración pasiva con `netsh`, interpreta salida en español o inglés
y filtra por la pareja exacta SSID+BSSID del registro local. Solo después del filtro crea el
JSON público. No conecta, desconecta, captura tráfico ni prueba contraseñas.

## Ejecución segura

Primero crear fuera del repositorio un archivo de autorización con alcance
`passiveDiscovery`. No registrar claves. Para revisar sin hardware:

```powershell
python -m motor_wifi --authorization examples/autorizacion-saneada.json --input examples/netsh-redes-saneadas.txt
```

Para una ejecución local real, omitir `--input` únicamente después de registrar el permiso:

```powershell
python -m motor_wifi --authorization C:\ruta\privada\autorizacion-local.json
```

El archivo privado debe permanecer fuera de Git. Si `confirmed` no es el booleano `true`, el alcance no es `passiveDiscovery`,
falta una red o el BSSID es inválido, el proceso termina con código 2 antes de emitir datos.

## Evidencia saneada

El fixture contiene una red autorizada y otra fuera de alcance, ambas sintéticas. Las pruebas
confirman que solo se entrega `lab-ap-01-radio-5g`, que el BSSID no sale en el JSON y que el
nombre de la red ajena tampoco aparece serializado.
