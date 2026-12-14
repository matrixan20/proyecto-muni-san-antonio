// Datos oficiales de las 5 Rutas Audioguiadas de San Antonio (temporada 2026-2027).
// Para conectar audios reales, coloca los archivos .mp3 en web/audios/<ruta>/ o actualiza el campo 'audio'.
// Nota de veracidad (Temperatura 0.0): las coordenadas lat/lng son referenciales y deben validarse en terreno.
window.RUTAS_SAN_ANTONIO = [
  {
    "id": "borde_costero",
    "nombre": "San Antonio Borde Costero",
    "subtitulo": "Miradas del Puerto",
    "color": "#4C67A7",
    "color_texto": "#FEFEFE",
    "sector_catalogo": "San Antonio",
    "alianza": "Herencia costera · Chile Cultura",
    "duracion_est": "75 a 90 min",
    "distancia_est": "3,8 km",
    "dificultad": "Baja - Media (urbano y pendiente en mirador)",
    "como_llegar": [
      "Desde Santiago: Ruta 78 (Autopista del Sol), trayecto aproximado de 1 hora y 30 minutos.",
      "En bus: salidas frecuentes desde Terminal Alameda y Terminal San Borja hacia San Antonio.",
      "Conexiones locales: Ruta G-94-F hacia el litoral norte y Ruta G-866 hacia Cartagena."
    ],
    "aviso_especial": "Faro Punta Panul requiere agendar visita previamente escribiendo a Faropanul@directemar.cl.",
    "resumen": "Recorrido por hitos urbanos que conectan la vida portuaria, el comercio tradicional, la memoria ferroviaria y las expresiones populares de San Antonio, desde el Talud 21 de Mayo hasta Punta Panul.",
    "url_drive_oficial": "https://drive.google.com/drive/folders/1c1gTof8A26uvHICVasXumsrkj0bRwMlJ?usp=drive_link",
    "sello_nombre": "Guardia del Faro",
    "paradas": [
      {
        "orden": 1,
        "nombre": "Talud 21 de Mayo",
        "lat": -33.5975,
        "lng": -71.6105,
        "audio": "audios/san_antonio/1.- Talud 21 de Mayo.mp3",
        "resumen": "Punto panorámico inicial sobre la bahía, la actividad portuaria y los cerros tradicionales de San Antonio.",
        "relato": "San Antonio es una ciudad que creció mirando al mar. Desde el Talud 21 de Mayo se aprecia la relación entre los barrios en altura, la caleta y el puerto clave para Chile, construido por generaciones de trabajadores y familias llegadas desde distintos puntos del país."
      },
      {
        "orden": 2,
        "nombre": "Paseo Bellamar",
        "lat": -33.592,
        "lng": -71.6132,
        "audio": "audios/san_antonio/2.- Paseo Bellamar.mp3",
        "resumen": "Borde costero emblemático junto a Caleta Pacheco Altamirano, artesanía local y vista a las embarcaciones.",
        "relato": "Junto a la Caleta Pacheco Altamirano, el Paseo Bellamar reúne la vida de pescadores artesanales, puestos de artesanía local y gastronomía marina. Es uno de los espacios más representativos de la herencia costera y la memoria del litoral."
      },
      {
        "orden": 3,
        "nombre": "Plaza de Armas de San Antonio",
        "lat": -33.5882,
        "lng": -71.6122,
        "audio": "audios/san_antonio/3.- Plaza de Armas de San Antonio.mp3",
        "resumen": "Centro cívico e histórico rodeado de galerías comerciales y huellas del antiguo ferrocarril.",
        "relato": "En torno a la Plaza de Armas de San Antonio convergen el pulso cotidiano de la comuna, los vestigios de la llegada del antiguo ferrocarril y el comercio tradicional que dio vida al casco urbano."
      },
      {
        "orden": 4,
        "nombre": "Bombero Molina",
        "lat": -33.5867,
        "lng": -71.61,
        "audio": "audios/san_antonio/4.- Bombero Molina.mp3",
        "resumen": "Sector comercial histórico donde resisten oficios y locales clásicos como Calzados Denia.",
        "relato": "Sus calles reflejan el paso del tiempo a través de galerías y locales históricos como la tradicional Calzados Denia, que aún resisten como símbolos de memoria viva, trabajo familiar e identidad porteña."
      },
      {
        "orden": 5,
        "nombre": "Boulevard Negra Ester",
        "lat": -33.585,
        "lng": -71.6085,
        "audio": "audios/san_antonio/5.- Boulevard Negra Ester.mp3",
        "resumen": "Homenaje a la cultura popular porteña, la cueca chora, el jazz guachaca y el teatro chileno.",
        "relato": "San Antonio es cuna de expresiones artísticas populares como la cueca chora y el jazz guachaca. Este boulevard celebra las historias de trabajo, resistencia y vida porteña inmortalizadas en la obra La Negra Ester."
      },
      {
        "orden": 6,
        "nombre": "Borde Costero Norte",
        "lat": -33.5825,
        "lng": -71.6205,
        "audio": "audios/san_antonio/6.- Borde Costero Norte.mp3",
        "resumen": "Tramo abierto hacia el Pacífico que conecta el puerto con las quebradas y miradores hacia Panul.",
        "relato": "Avanzando hacia el norte se abre la vista al océano y al borde rocoso donde el paisaje urbano da paso a los acantilados costeros que acompañan la llegada al promontorio de Punta Panul."
      },
      {
        "orden": 7,
        "nombre": "Faro Punta Panul",
        "lat": -33.5758,
        "lng": -71.6238,
        "audio": "audios/san_antonio/7.- Faro Punta Panul.mp3",
        "resumen": "Hito marítimo histórico que guía a las naves hacia el puerto. Recuerda agendar visita previa.",
        "relato": "El Faro Punta Panul marca el cierre del recorrido sobre el litoral de San Antonio. Para ingresar al recinto se debe agendar visita previamente enviando un correo a Faropanul@directemar.cl."
      }
    ]
  },
  {
    "id": "desembocadura",
    "nombre": "Ribera Río Maipo",
    "subtitulo": "Donde el río abraza el mar",
    "color": "#16B7CB",
    "color_texto": "#111827",
    "sector_catalogo": "Llolleo",
    "alianza": "Sitio IBA · Conservación humedal costero",
    "duracion_est": "60 a 80 min",
    "distancia_est": "3,2 km",
    "dificultad": "Baja (terreno plano y arena)",
    "como_llegar": [
      "Acceso peatonal recomendado: locomoción colectiva hacia Tejas Verdes, bajar en El Arrayán con Carmelo González y caminar hasta Luis Martínez Cruz para cruzar el puente peatonal.",
      "En vehículo particular: desde San Antonio centro tomar Av. Barros Luco, girar por Divina Providencia, continuar por Diego Portales y Av. La Playa hasta el acceso señalizado."
    ],
    "aviso_especial": "Zona sensible de nidificación y descanso de aves (más de 190 especies). Transita por senderos habilitados y sin mascotas sueltas.",
    "resumen": "Recorrido por puntos estratégicos de la ribera, desembocadura del Río Maipo y Ojos de Mar para conocer la biodiversidad, los cuerpos de agua y el ecosistema del humedal costero.",
    "url_drive_oficial": "https://drive.google.com/drive/folders/1yhuldJ6s-v6Fr2dZyI_g79Shg2uoEhpL?usp=sharing",
    "sello_nombre": "Avistador del Estuario",
    "paradas": [
      {
        "orden": 1,
        "nombre": "Estero El Sauce",
        "lat": -33.6115,
        "lng": -71.6152,
        "audio": "audios/desembocadura/1-. Estero El Sauce.mp3",
        "resumen": "Punto de inicio junto al curso de agua que alimenta el sistema húmedo cercano a Parque DYR.",
        "relato": "El recorrido parte junto al Estero El Sauce, corredor de agua dulce que conecta el sector interior con el humedal costero y sustenta vegetación y fauna nativa."
      },
      {
        "orden": 2,
        "nombre": "Estuario Río Maipo",
        "lat": -33.6172,
        "lng": -71.6225,
        "audio": "audios/desembocadura/2-. Estuario Rio Maipo.mp3",
        "resumen": "Encuentro de agua dulce y salada, tradicional espacio de pesca artesanal y observación de aves.",
        "relato": "En el estuario se mezclan las aguas del Río Maipo con el Pacífico. Tradicionalmente ha sido sitio de pesca artesanal y recolección, reflejando el modo de vida de sus habitantes y su vínculo con el río."
      },
      {
        "orden": 3,
        "nombre": "Desembocadura y Playa de Llolleo",
        "lat": -33.611,
        "lng": -71.6305,
        "audio": "audios/desembocadura/3-. Desembocadura y Playa de Llolleo.mp3",
        "resumen": "Zona reconocida como Important Bird and Biodiversity Area (IBA) con más de 190 especies de aves.",
        "relato": "Este humedal costero es hábitat de una gran diversidad de aves migratorias y locales, con más de 190 especies registradas. Es uno de los puntos de avistamiento más destacados de la zona central de Chile."
      },
      {
        "orden": 4,
        "nombre": "Lagunita de Llolleo",
        "lat": -33.6062,
        "lng": -71.6258,
        "audio": "audios/desembocadura/4-. Lagunita de Llolleo.mp3",
        "resumen": "Espejo de agua costero que funciona como refugio de alimentación y descanso de aves.",
        "relato": "La Lagunita de Llolleo forma parte de los cuerpos de agua que resguardan la biodiversidad local, ofreciendo calma frente al oleaje abierto del litoral."
      },
      {
        "orden": 5,
        "nombre": "Laguna Sur (Ojos de Mar)",
        "lat": -33.602,
        "lng": -71.622,
        "audio": "audios/desembocadura/5-. Laguna Sur.mp3",
        "resumen": "Primer cuerpo principal de los Ojos de Mar, espacio prioritario de conservación.",
        "relato": "Los Ojos de Mar son cuerpos de agua de gran valor ambiental y escénico, considerados espacios prioritarios para la conservación del ecosistema costero de San Antonio."
      },
      {
        "orden": 6,
        "nombre": "Laguna Norte (Ojos de Mar)",
        "lat": -33.5968,
        "lng": -71.62,
        "audio": "audios/desembocadura/6-. Laguna Norte.mp3",
        "resumen": "Cierre de la ruta con vistas abiertas al océano y al humedal urbano costero.",
        "relato": "La llegada en Laguna Norte resume el valor educativo, ambiental y turístico de la desembocadura, invitando a cuidar el rol fundamental del Río Maipo en la historia y el desarrollo de la provincia."
      }
    ]
  },
  {
    "id": "lo_gallardo",
    "nombre": "Pueblo Típico Lo Gallardo",
    "subtitulo": "Encantos de un pueblo típico",
    "color": "#F49935",
    "color_texto": "#111827",
    "sector_catalogo": "Lo Gallardo",
    "alianza": "Enoturismo Chile · Tradición rural y amasandería",
    "duracion_est": "60 min",
    "distancia_est": "2,6 km",
    "dificultad": "Baja (caminata rural tranquila)",
    "como_llegar": [
      "Desde San Antonio: tomar dirección al Puente Lo Gallardo y, antes de cruzarlo, girar a la izquierda hacia el acceso al pueblo (unos 10 minutos en vehículo).",
      "Desde Leyda: acceder por Ruta 78 y luego Ruta G-904 rumbo a San Antonio hasta el acceso norte (unos 15 minutos en vehículo).",
      "Locomoción colectiva: micro con recorrido a Lo Gallardo desde San Antonio o colectivo desde Llolleo."
    ],
    "aviso_especial": "Sector rural con señal móvil intermitente en algunos tramos junto a la ribera del Maipo.",
    "resumen": "Recorrido por la historia rural, las canteras de piedra, la tradición del pan amasado en horno de barro, las leyendas del Callejón del Diablo y el histórico Puente Viejo sobre el Río Maipo.",
    "url_drive_oficial": "https://drive.google.com/drive/folders/11S6kQ7KDiVR0o53ZH0mHimHEErAHu8lT?usp=sharing",
    "sello_nombre": "Pan y Leyenda",
    "paradas": [
      {
        "orden": 1,
        "nombre": "Escuela Poeta Huidobro",
        "lat": -33.6288,
        "lng": -71.5925,
        "audio": null,
        "resumen": "Inicio del recorrido en el acceso tradicional de la localidad junto a Av. San Juan.",
        "relato": "La historia de Lo Gallardo se remonta al siglo XVIII, en tierras que antes habitaron pueblos originarios. Desde este punto comienza un paseo tranquilo por la identidad comunitaria del pueblo."
      },
      {
        "orden": 2,
        "nombre": "Canteras de Lo Gallardo",
        "lat": -33.6312,
        "lng": -71.588,
        "audio": null,
        "resumen": "Memoria del oficio cantero que marcó el desarrollo arquitectónico y laboral de la zona.",
        "relato": "A lo largo del tiempo Lo Gallardo se consolidó como sector agrícola, artesanal y cantero. Las canteras de piedra forman parte clave del relato laboral que dio forma a la provincia."
      },
      {
        "orden": 3,
        "nombre": "Amasanderías de Lo Gallardo",
        "lat": -33.6335,
        "lng": -71.5845,
        "audio": null,
        "resumen": "Tradición del pan amasado y empanadas en horno de barro, cerca del Callejón del Diablo.",
        "relato": "Lo Gallardo destaca por la calidez de su gente, sus amasanderías en hornos de barro y sus leyendas locales como el Callejón del Diablo y la figura de los brujos, hoy símbolo de la localidad."
      },
      {
        "orden": 4,
        "nombre": "Plaza del Río",
        "lat": -33.636,
        "lng": -71.589,
        "audio": null,
        "resumen": "Espacio comunitario junto al paisaje ribereño, cercano a hitos como la Capilla del Perpetuo Socorro y la Casa de la Momo.",
        "relato": "Elementos patrimoniales como la Capilla del Perpetuo Socorro, construida por vecinos, y la histórica Casa de la Momo representan la identidad viva de Lo Gallardo frente al Río Maipo."
      },
      {
        "orden": 5,
        "nombre": "Chacras",
        "lat": -33.634,
        "lng": -71.596,
        "audio": null,
        "resumen": "Paisaje agrícola ribereño que abastece de productos frescos a la comuna.",
        "relato": "El camino junto a las chacras muestra la vocación agrícola que ha sostenido a las familias del sector durante generaciones, en directa relación con las aguas del Maipo."
      },
      {
        "orden": 6,
        "nombre": "Puente Caído de Lo Gallardo",
        "lat": -33.6295,
        "lng": -71.6015,
        "audio": null,
        "resumen": "Histórico Puente Viejo sobre el Río Maipo, cierre emblemático de la ruta.",
        "relato": "El recorrido concluye en el histórico Puente Viejo de Lo Gallardo, un paso emblemático sobre el Río Maipo que ha sido testigo del crecimiento y los cambios del pueblo."
      }
    ]
  },
  {
    "id": "llolleo",
    "nombre": "Llolleo Urbano",
    "subtitulo": "Llolleo Histórico: Huellas del ayer",
    "color": "#EC6B83",
    "color_texto": "#111827",
    "sector_catalogo": "Llolleo",
    "alianza": "Chile Cultura · Patrimonio urbano y museal",
    "duracion_est": "60 a 75 min",
    "distancia_est": "3,1 km",
    "dificultad": "Baja (caminata urbana)",
    "como_llegar": [
      "En vehículo desde Santiago: Ruta 78 hasta el acceso a Llolleo por Av. Chile o Av. Barros Luco (1 hora y 30 minutos aprox.). Desde San Antonio centro son 10 minutos por Av. Barros Luco.",
      "En bus: servicios desde Terminal Alameda o San Borja; la mayoría realiza parada en Llolleo antes de llegar al terminal de San Antonio."
    ],
    "aviso_especial": "Verifica los horarios de atención del Museo de Historia Natural e Histórico de San Antonio (MUSA) antes de finalizar el recorrido.",
    "resumen": "Recorrido patrimonial por el tradicional balneario del siglo XX, conectando la ex Estación de Ferrocarriles, la Plaza del Corazón, arquitectura histórica, el Cristo del Maipo y el MUSA.",
    "url_drive_oficial": "https://drive.google.com/drive/folders/1K_MEDTT0rONpoZ_vPuwiqLvmJ7SAbMD7?usp=sharing",
    "sello_nombre": "Memoria del Tren",
    "paradas": [
      {
        "orden": 1,
        "nombre": "Ex Estación de Llolleo",
        "lat": -33.6068,
        "lng": -71.6095,
        "audio": "audios/llolleo/1. Ex Estación de Llolleo.mp3",
        "resumen": "Recuerdo de la época dorada del tren como motor turístico y económico de Llolleo.",
        "relato": "La ex Estación de Ferrocarriles evoca el auge del tren durante el siglo XX, cuando visitantes de Santiago y otras ciudades llegaban cada verano a hospedarse en hoteles históricos del sector."
      },
      {
        "orden": 2,
        "nombre": "Plaza de Llolleo",
        "lat": -33.6122,
        "lng": -71.6098,
        "audio": "audios/llolleo/2. Plaza de Llolleo.mp3",
        "resumen": "Conocida como Plaza del Corazón, punto central de encuentro comunitario y comercio.",
        "relato": "Llolleo destaca por su plaza central, conocida como Plaza del Corazón, eje de reunión vecinal, arboledas tradicionales y memoria del antiguo balneario."
      },
      {
        "orden": 3,
        "nombre": "Club de Tenis y Colonia Escolar",
        "lat": -33.6175,
        "lng": -71.6115,
        "audio": "audios/llolleo/3. Club de Tenis y Colonía Escolar.mp3",
        "resumen": "Testimonio del auge veraniego y la vida social y deportiva del Llolleo clásico.",
        "relato": "Junto a antiguos hoteles como la Hostería de Tejas Verdes, el Hotel Miramar y el Gran Hotel Llolleo, la Ex Colonia Escolar y el Club de Tenis consolidaron la vocación turística y deportiva del sector."
      },
      {
        "orden": 4,
        "nombre": "Casa de Diego Dublé Urrutia",
        "lat": -33.6188,
        "lng": -71.6145,
        "audio": "audios/llolleo/4. Casa de Diego Duble Urrutia.mp3",
        "resumen": "Patrimonio literario y arquitectónico vinculado al Premio Nacional de Literatura.",
        "relato": "Este hito recuerda el paso y la huella cultural del poeta y Premio Nacional de Literatura Diego Dublé Urrutia, parte de la riqueza patrimonial de los barrios de Llolleo."
      },
      {
        "orden": 5,
        "nombre": "Plaza de San Expedito",
        "lat": -33.618,
        "lng": -71.6178,
        "audio": "audios/llolleo/5. Plaza de San Expedito.mp3",
        "resumen": "Espacio barrial donde confluyen fe, tradición popular y cercanía con la ribera.",
        "relato": "El recorrido por el sector poniente refleja el carácter de Llolleo, donde se entrelazan naturaleza, fe comunitaria, memoria y tradición popular."
      },
      {
        "orden": 6,
        "nombre": "MUSA · Cristo del Maipo",
        "lat": -33.6225,
        "lng": -71.601,
        "audio": "audios/llolleo/6. MUSA y Cristo del Maipo.mp3",
        "resumen": "Museo de Historia Natural e Histórico de San Antonio y mirador del Cristo del Maipo.",
        "relato": "El cierre reúne al Museo de Historia Natural e Histórico de San Antonio (MUSA), que resguarda la memoria natural y arqueológica comunal, junto a la panorámica del Cristo del Maipo sobre el valle."
      }
    ]
  },
  {
    "id": "parque_pineo",
    "nombre": "Excursión al Parque Piñeo",
    "subtitulo": "Biocorredor: Refugio y conexión",
    "color": "#ADCC54",
    "color_texto": "#111827",
    "sector_catalogo": "Llolleo",
    "alianza": "Ecosistema mediterráneo · Bosque esclerófilo",
    "duracion_est": "60 a 90 min",
    "distancia_est": "2,4 km",
    "dificultad": "Media (sendero natural de quebrada)",
    "como_llegar": [
      "En vehículo: por Av. Barros Luco girar a la izquierda en calle Curicó; en la rotonda tomar segunda salida a Ruta 66, luego salida hacia Santiago, Ramal Acceso al Puerto, salida Barrio Industrial y derecha.",
      "A pie o locomoción colectiva: micro o colectivo por Av. Barros Luco hasta Av. Los Aromos, cruzar antigua entrada de Estación Llolleo hacia calle Manuel Antonio Tocornal y girar a la derecha hasta la entrada peatonal."
    ],
    "aviso_especial": "Lleva calzado de sendero, agua y considera poca cobertura móvil dentro de la quebrada costera.",
    "resumen": "Excursión hacia la quebrada costera del Parque de la Naturaleza El Piñeo, donde la camanchaca sostiene un bosque esclerófilo y un biocorredor clave del ecosistema mediterráneo de Chile central.",
    "url_drive_oficial": "https://drive.google.com/drive/folders/15I-F6cD42pY1LLO4tV40nr0zeTsodM15?usp=sharing",
    "sello_nombre": "Guardián del Biocorredor",
    "paradas": [
      {
        "orden": 1,
        "nombre": "Estero El Sauce",
        "lat": -33.6152,
        "lng": -71.591,
        "audio": null,
        "resumen": "Entrada natural del biocorredor que enlaza la ciudad con las quebradas del Fundo de Llolleo.",
        "relato": "La zona central de Chile alberga un ecosistema mediterráneo presente en solo cinco regiones del planeta. Este primer punto introduce la conexión hídrica y biológica que da paso al parque."
      },
      {
        "orden": 2,
        "nombre": "Ex Mina de Cal Llolleo",
        "lat": -33.613,
        "lng": -71.5835,
        "audio": null,
        "resumen": "Hito histórico en las laderas que muestran el contraste entre solanas secas y umbrías húmedas.",
        "relato": "En este tramo se observan los contrastes de laderas solanas, secas y cálidas, frente a las umbrías frescas y húmedas, permitiendo la coexistencia de especies diversas en espacios cercanos."
      },
      {
        "orden": 3,
        "nombre": "Parque de la Naturaleza El Piñeo",
        "lat": -33.6085,
        "lng": -71.5765,
        "audio": null,
        "resumen": "Quebrada costera de bosque esclerófilo, funga y alto endemismo alimentada por la camanchaca.",
        "relato": "La humedad de la camanchaca y la neblina nocturna dan vida al bosque esclerófilo del Parque de la Naturaleza El Piñeo, refugio de flora, fauna y funga de alto endemismo y valor ecológico para el litoral central."
      }
    ]
  }
];
