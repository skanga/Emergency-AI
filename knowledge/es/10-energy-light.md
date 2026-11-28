# Energía, luz y electricidad sin la red

## Prioridades de energía

1. **Luz** (linternas, lámparas).
2. **Comunicación** (radio, cargar el celular para usar mapas y archivos offline).
3. **Conservación de alimentos y medicamentos** (refrigerador para la insulina, por ejemplo).
4. **Bombeo de agua**, herramientas.

Ahorre: la luz LED gasta hasta 10 veces menos que una bombilla incandescente.

## Luz sin electricidad

- **Linternas LED a pilas, a dinamo (manivela) o solares.** Prefiera modelos que usen pilas comunes (AA/AAA) y tenga pilas recargables NiMH.
- **Lámparas/velas:** prefiera linternas a pilas. Use solo lámparas fabricadas para ese fin con el combustible indicado y soportes estables, lejos de ropa de cama y niños; apáguelas antes de dormir o salir. No improvise lámparas de frascos de vidrio o grasa.
- **Botella de luz (litro de luz):** una botella PET con agua y un poco de lejía / cloro doméstico (hipoclorito de sodio) encajada en el techo ilumina las habitaciones durante el día como una bombilla de ~50 W.

## Sistema solar simple (lo más útil a largo plazo)

Componentes:
1. **Panel solar** (ej.: 100–200 W, 12 V o 18 V nominal).
2. **Controlador de carga** (PWM o MPPT) — obligatorio, protege la batería.
3. **Batería** (12 V): de litio LiFePO4 (dura más, 2.000+ ciclos) o de plomo-ácido estacionaria/automotriz (más barata, no la descargue por debajo del 50%).
4. **Inversor** (12 V → 127/220 V) solo si necesita aparatos de enchufe; use un cargador USB regulado compatible o iluminación de 12 V compatible con la tensión, con fusibles adecuados; nunca conecte USB directamente a una batería de 12 V.

**Cuenta rápida:** energía (Wh) = potencia (W) × horas.
- Un panel de 100 W genera, en promedio, **300–500 Wh por día** en Brasil (3–5 horas de sol pleno equivalente; valores similares en la mayor parte de América Latina tropical).
- Celular: ~15 Wh por carga. Bombilla LED de 9 W durante 5 h: 45 Wh. Radio: 5 Wh. Laptop: 50–80 Wh por carga.
- Refrigerador pequeño eficiente: ~600–1.000 Wh/día (necesita 2–3 paneles y una batería grande).

Conexiones: panel → controlador → batería → cargas. Use un fusible cerca de la batería y el calibre de cable adecuado (12 V exige cables gruesos para que no se calienten).

## Baterías de auto y generadores

- Una batería de automóvil puede alimentar equipos compatibles de 12 V mediante conectores adecuados con fusibles. Nunca encienda un motor dentro del garaje para cargarla; los gases de escape son peligrosos. Proteja los terminales contra cortocircuitos.
- **Generador a combustión:** siempre **al aire libre**, a más de 6,1 m (20 pies) de puertas, ventanas y entradas de ventilación, con el escape alejado de edificios. Use alarmas de CO con batería. El monóxido de carbono mata. Guarde el combustible en bidones apropiados; la gasolina se degrada en 3–6 meses sin estabilizador (el diésel dura más).
- Nunca alimente el cableado de la casa conectando un generador a un enchufe de pared. Para los circuitos de la casa, un electricista cualificado debe instalar una conexión de transferencia aprobada. De lo contrario, conecte aparatos adecuados directamente mediante cables exteriores de capacidad correcta, siguiendo las instrucciones del generador.

## Energía mecánica y otras

- **Bicicleta con dinamo/generador:** carga baterías pequeñas (esfuerzo considerable para poca energía).
- **Microgenerador hidráulico** en un arroyo con desnivel: genera energía 24 h — excelente si existe la fuente.
- **Leña:** la energía más simple para cocinar y calentar. Manéjela: corte ramas en vez de árboles enteros, plante árboles de crecimiento rápido, seque la leña durante meses (la leña verde rinde la mitad y hace mucho humo).
- **Cocina solar** para cocinar sin leña (vea [Comida](04-food.md)).

## Dispositivos y datos

Mantenga la información sin conexión disponible durante cortes de electricidad o internet: guarde copias de los datos en dispositivos cargados.

- Mantenga este kit (Emergency AI + bases Kiwix) en una **memoria USB y un disco duro externo**, y una copia en una laptop de bajo consumo.
- Una laptop ejecutando la IA local gasta ~30–60 W mientras responde; una computadora pequeña (mini PC, Raspberry Pi 5) gasta ~5–15 W.
- Proteja los aparatos electrónicos de la humedad (sílica gel, bolsas herméticas) y de los picos de tensión.

> Fuentes: CDC — Generator safety and carbon monoxide (https://www.cdc.gov/carbon-monoxide/); CRESESB/CEPEL — Manual de Engenharia para Sistemas Fotovoltaicos (2014); Liter of Light (litrodeluz).

> Correcciones de seguridad verificadas 2026-11-28: [Red Cross: generator safety](https://www.redcross.org/get-help/how-to-prepare-for-emergencies/types-of-emergencies/power-outage/safe-generator-use.html), [CDC: CO prevention](https://www.cdc.gov/carbon-monoxide/about/index.html).

> 2026-11-28: [USFA: candle fire safety](https://www.usfa.fema.gov/prevention/home-fires/prevent-fires/candle/).
