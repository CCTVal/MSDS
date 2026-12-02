## Configuración de carga en `platformio.ini`

El entorno `teensy31` compila el firmware con el framework Arduino para la placa Teensy 3.1 (MK20DX256). Para la carga no usa el cargador USB de Teensy: invoca OpenOCD con un ST-Link compatible conectado al MK20DX por SWD.

La configuración de programación se encuentra en el archivo "platformio.ini". Este selecciona el adaptador ST-Link (`interface/stlink.cfg`), el protocolo SWD y el objetivo Kinetis K (`target/kx.cfg`). PlatformIO descarga OpenOCD como paquete del proyecto.

Al ejecutar `pio run -t upload` desde esta carpeta, el comando personalizado de OpenOCD inicializa el objetivo, hace un borrado masivo de la flash, programa el archivo generado por PlatformIO, verifica la escritura y reinicia el chip. **El borrado masivo elimina todo el contenido de la flash**, no solo el firmware anterior.

En el archivo "platformio.ini" la sección `debug_server` configura OpenOCD para la depuración personalizada de PlatformIO; la carga de fw está definida en la sección `upload_command`. 

**Nota importante:** Cuando se realiza una carga de fw por primera vez a un chip MK20DX, este viene protegido de fábrica por lo que dentro del primer volcado de firmware se debe hacer un reinicio del chip mientras se realiza la carga. Usualmente esto se hace de forma automática utilizando el pin RST/NRST disponible en el chip y en el STLink V2, sin embargo, este método no me funcionó para realizar la carga inicial. A continuación se detallan los pasos seguidos para realizar la primera carga de firmware con un chip en blanco de fábrica. 

### Pasos para programar un chip MK20DX nuevo

1. Manteniendo el programador STLink V2.0 desconectado del computador, conecte los pines SWDIO, SWCLK, 3V3 y GND con los respectivos pines de programación del chip MK20DX. 

| STLink V2.0 | MK20DX | 
| ----------- | ------ | 
| 3V3         | 3V3    |
| GND         | GND    | 
| SWDIO       | PTA3   | 
| SWCLK       | PTA0   | 
|             | RESET -> dejar cable habilitado para conectarlo a GND posteriormente | 

2. Habilite el pin RST del chip MK20DX y un pin GND del STLink V2.0 para posterior mente hacer contacto entre ellos por una fracción de segundo. 

3. Conecte el programador STLink V2.0 al computador y verifique que la luz de energización enciende. 

4. Inicie el proceso de carga de firmware desde PlatformIO. Cuando en el terminal de carga se muestre el aviso `Info: MDM: Press RESET button now if possible.`, haga contacto por un breve instante el pin RST del MK20DX con el pin GND del STLinkV2.0, habilitados en el paso 2. 

5. Si la carga fue realizada correctamente debería ser visible en los mensajes de la consola de carga. Se recomienda que el primer firmware de carga haga una operación sencilla, como un LED Toggle, para verificar que el chip fue programado correctamente.  



