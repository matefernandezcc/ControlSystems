Para subir de 6 a 8 con Civale la clave no es recitar teoría de memoria, sino **llevar vos el ritmo de la demo** mostrando que *encontraste* todos los bloques de Teoría de Control en un sistema real y que lo conectás con lo que vieron en el laboratorio (Arduino + IoT). Si vos mismo vas nombrando los conceptos mientras los demostrás en vivo en `app.py`, le sacás las preguntas de la boca.

---

### Preparación 1 minuto antes de pasar
1. Abrí el simulador: `.venv/bin/python codigo/app.py`
2. Activá el **Modo Proyector** (se ve grande y prolijo) y dejá desplegado el **Diagrama de bloques en vivo**.
3. Dejalo en **Pestaña 1** en `t = 0`, velocidad **`2x` o `5x`** (para que se mueva ágil mientras hablás, aclarando que el tiempo físico sigue siendo 1:1).

---

### Guión de defensa en 5 actos (6 a 8 minutos en total)

#### Acto 1 — El problema real y el puente con la física del silicio (1 min)
> *"Profe, nosotros elegimos un sistema real de centros de datos: el control de uso de CPU mediante **DVFS** (Dynamic Voltage and Frequency Scaling). El problema es que si dejás el procesador siempre al palo, consume muchísimo —porque la potencia escala al cubo con la frecuencia— y se calienta hasta entrar en **corrida térmica**. Y si esperás a escalar agregando servidores nuevos, levantar una máquina virtual tarda entre 30 y 120 segundos; mientras tanto el servidor actual colapsa. Por eso el DVFS es la primera línea de defensa en tiempo real."*

*(Acá ya le tiraste el centro: mencionaste la corrida térmica que él explicó en clase y por qué el sistema necesita control automático.)*

---

#### Acto 2 — Recorrer el Diagrama de Bloques en vivo (1,5 min)
Señalá el **Diagrama de Bloques** que está arriba del gráfico mientras apretás **▶ Iniciar** (dejá correr unos 15–20 segundos en régimen normal):
> *"Siguiendo el criterio de la cátedra, en vez de describir la compu en general, identificamos la estructura del lazo cerrado:*
> - ***Entrada / Setpoint ($\theta_i$):** fijamos **75%** de CPU, que normalizado a tensión industrial de 0 a 5 V equivale a **3.75 V**. Dejamos un 25% de margen de reserva.*
> - ***Realimentación ($H$):** medimos con los contadores internos del procesador (MSR) y un DAC de 12 bits (ganancia $H = 0.05\text{ V/\%}$) que devuelve $f(t)$ al punto suma.*
> - ***Error y Controlador ($G_c$):** entra por un ADC al **PID digital con banda muerta de $\pm 5\%$** (entre 70% y 80%). Fíjese ahora en pantalla: el tráfico fluctúa todo el tiempo, pero como el error está dentro de la banda muerta, la señal de control **$u(t)$ vale cero** y el actuador DVFS queda quieto en 2.40 GHz. Así evitamos el **chattering** y el desgaste del silicio.*
> - ***Escala temporal:** cada paso $t$ del simulador equivale exactamente a **$\Delta t = 1.0\text{ segundo real}$** del servidor (con inercia de planta $\tau = 4\text{ s}$ y retenedor ZOH $a = 0.7788$). Aunque acá aceleremos la reproducción visual para no esperar 5 minutos reales, el paso físico sigue siendo 1 segundo."*

---

#### Acto 3 — Demostración en vivo: Perturbaciones + Sintonización sin reiniciar (2,5 min)
Acá es donde se gana la promoción, porque le mostrás el lazo reaccionando **en vivo**:

1. **Inyectá Ataque DoS manual** (tilde `Inyectar Ataque DoS AHORA`) y activá 10 segundos el **desglose P/I/D**:
   > *"Acá le inyecto la **perturbación externa $P_1$ (un ataque DoS de +4500 req/s)**. Como la planta tiene inercia ($\tau = 4\text{ s}$), el uso sube en rampa y sale de la banda muerta. Fíjese en el término **Derivativo ($K_d$)** cómo pega un salto apenas cambia la pendiente del error: anticipa la subida y empuja al actuador DVFS hasta el tope Turbo de **3.60 GHz** para amortiguar el golpe."*
   - **Destildá el DoS** y mostrá cómo vuelve solo a la banda muerta sin oscilar y baja la frecuencia para ahorrar energía.

2. **Inyectá Falla Térmica manual** (tilde `Provocar Falla Térmica AHORA` a 95°C):
   > *"Ahora meto la **perturbación interna $P_2$**: falla la refrigeración y el silicio pasa los 90°C. Ahí salta la protección física **PROCHOT#** (Thermal Throttling): el hardware recorta la capacidad al 60% y clava un techo físico en **2.60 GHz**. Acá se ve un criterio clave de control: **el actuador satura**. Por más que el PID pida más frecuencia, no puede violar el límite físico del hardware; el lazo queda dinámicamente abierto y por eso le pusimos **anti-windup** al integrador, para que cuando vuelva la refrigeración no quede 'pasado de rosca'."*
   - **Destildá la Falla Térmica** y mostrá cómo se recupera limpio.

3. **Cambiá el Setpoint en caliente (sin reiniciar)** — ej. bajalo de 75% a **60%** mientras corre (o **Pausá** con `Espacio`, cambialo y avanzá paso a paso con `→`):
   > *"Además, como usted pidió, si modificamos el setpoint en caliente —por ejemplo a 60%— **no se reinicia la simulación**: el simulador marca el cambio en el gráfico y vemos el transitorio real desde el estado actual hasta que el lazo converge al nuevo valor."*

---

#### Acto 4 — El golpe final: Pestaña 2 (Comparativa A vs. B en simultáneo) (1 min)
Pasá a la **Pestaña 2 (`Comparativa en Vivo: Lazo A vs. Lazo B`)**, dejá el preset por defecto (*Banda Muerta ±5% vs. Sin Banda Muerta 0%*) y apretá **⚡ Lote 300 s** (o dejalo correr rápido a `10x`):
> *"Por último, armamos esta vista comparativa donde dos lazos corren **en simultáneo bajo exactamente las mismas perturbaciones**. El azul es nuestro diseño con banda muerta de $\pm 5\%$ y el naranja es el mismo PID sin banda muerta. Mire la tabla de arriba: el error medio es prácticamente el mismo, pero el lazo sin banda muerta hace **más de 200 conmutaciones del actuador DVFS** (puro chattering), mientras que el nuestro reduce las intervenciones a menos de un tercio."*

*(Si te sobra 20 segundos, podés mencionar de pasada que también tienen el preset *PID vs. Solo Proporcional* para ver cómo sin $K_i$ queda error estacionario.)*

---

#### Acto 5 — El puente con la práctica de Arduino del laboratorio (1 min)
Cerrá conectándolo con la práctica donde te anotó el nombre (¡a Civale le encanta ver esa integración entre bloques de la materia!):
> *"Y una cosa que me cerró muchísimo después de la práctica de la semana pasada en el laboratorio con el **Arduino Mega, el sensor ultrasónico, el Bluetooth HC-06 y MySQL**, es que la arquitectura que planteamos en el informe para el monitoreo térmico del rack es exactamente el mismo patrón:*
> - *En la práctica teníamos un **sensor físico de campo** (el ultrasónico) leído por un microcontrolador, un **acceso inalámbrico** (HC-06 desde el celular para prender/apagar la medición) y la persistencia estructurada en **MySQL** (la capa IT).*
> - *Acá en el servidor es lo mismo pero a escala de data center: sensores ambientales IoT en el rack (temperatura/humedad) mandando **tráfico transaccional con asimetría ascendente** por MQTT hacia un **Edge Gateway** que hace de puente entre el acceso de campo y la red de transporte, para actuar preventivamente sobre los ventiladores a 80°C antes de llegar al throttling de 90°C, y guardar el histórico en base de datos para mantenimiento predictivo."*

---

### Mini-machete por si te repregunta algo puntual (respuestas de 10 segundos)
- **¿Por qué no lazo abierto?** Porque ni el tráfico de usuarios ni una falla de cooler son predecibles (son estocásticos); sin realimentación el CPU colapsa al 100% sin que nadie corrija.
- **¿Por qué $\Delta t = 1\text{ s}$ y no 1 ms?** Porque aunque el hardware cambia frecuencia en microsegundos, medir el % real de CPU necesita una ventana de integración (~0.5 a 1 s) para promediar el ruido de los hilos del sistema operativo.
- **¿Qué hace cada letra del PID?** **$K_p$** corrige proporcional al error de ahora; **$K_i$** acumula error pasado para llevar el error estacionario a cero (con *anti-windup* para que no explote cuando satura); **$K_d$** mira la pendiente del error y se anticipa al golpe brusco de un DoS.
- **¿Por qué realimentación negativa si subir frecuencia baja la CPU?** Justamente porque la ganancia de la planta es negativa ($\partial y / \partial f < 0$): cuando la CPU pasa el setpoint ($y > \theta_i$), el controlador invierte el signo de modo que $u > 0$ suba los GHz y baje el % de CPU, asegurando realimentación global negativa (estable).
- **¿Dónde iría Machine Learning si te lo enlaza?** Nunca *adentro* del lazo PID (sumaría latencia, consumo y riesgo de caja negra ante corrida térmica), sino *arriba*, a nivel de cluster/data center, usando los datos históricos para predecir picos antes de los 30–120 s del escalado horizontal.

Con ese orden de 5 actos mostrás dominio del código, teoría de control aplicada sin humo y conexión directa con la práctica de Arduino. Si querés, practicamos alguna parte específica o te armo una hojita de ayuda rápida.