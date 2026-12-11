# Pension Agent AWS

RollBot es un agente informativo sobre pensiones y AFOREs en Mexico. Su objetivo es orientar
sobre el IMSS, el ISSSTE, la CONSAR y los tramites de seguridad social, con herramientas
deterministas para calculos y consultas de referencia.

El proyecto combina:

- AWS Bedrock AgentCore Runtime.
- Strands Agents para el ciclo de conversaciones y herramientas.
- Amazon Bedrock para el modelo de lenguaje.
- AWS CDK para la infraestructura.
- GitHub Actions con OpenID Connect para desplegar desde GitHub.
- Bedrock Guardrails y controles locales de privacidad y alcance.
- Una interfaz de prueba en Hostinger que llama a una API autenticada en AWS.

## Estado del proyecto

| Componente | Estado |
|---|---|
| Prompt del agente | Implementado |
| Herramientas Ley 73 | Implementadas |
| Herramientas Ley 97 | Implementadas parcialmente; bloqueadas sin factor CONSAR verificado |
| Proyeccion por acumulacion | Implementada con limites documentados |
| Consulta de AFOREs | Implementada contra SQLite local |
| Busqueda normativa | Implementada; requiere Knowledge Base |
| Redaccion local de PII | Implementada |
| Guardrail de Bedrock | Implementado |
| Evaluaciones locales | Implementadas |
| Runtime AgentCore | Implementado como contenedor HTTP |
| Infraestructura CDK | Implementada |
| Despliegue por GitHub Actions | Sintaxis y rol OIDC configurados |
| Interfaz web | Implementada; requiere configurar y publicar los archivos de prueba |
| Integracion con Hostinger | Pendiente de despliegue y verificacion |

## Arquitectura

```text
Hostinger / pagina web -- API publica (sin inicio de sesion)
          |
          | HTTPS + token de identidad
          v
API Gateway -- Lambda -- Bedrock AgentCore Runtime
          |
          +-- Strands Agent
          |     +-- Prompt del sistema
          |     +-- Modelo Bedrock
          |     +-- Herramientas Python
          |
          +-- Guardrail de Bedrock
          +-- Redaccion local de PII
          +-- Knowledge Base opcional
          +-- Base SQLite de referencia
```

El runtime expone el protocolo HTTP de AgentCore:

- `POST /invocations`: envia el campo `prompt`.
- `GET /ping`: verifica que el proceso esta disponible.

La implementacion principal esta en `runtime/agent_app.py`. El runtime convierte las funciones
existentes en herramientas de Strands y no ejecuta calculos financieros a mano dentro del modelo.

## Herramientas disponibles

| Herramienta | Entrada principal | Resultado |
|---|---|---|
| `buscar_normatividad` | Consulta y numero de resultados | Fragmentos recuperados y fuentes |
| `consultar_afores` | AFORE opcional y anio opcional | IRN y comisiones |
| `calcular_pension_ley73` | Edad, semanas y salario diario | Cuantia estimada Ley 73 |
| `calcular_pension_ley97` | Edad, semanas y saldo | Error controlado hasta verificar el factor |
| `proyectar_pension_por_acumulacion` | Edad, saldo, salario diario y rendimiento | Saldo proyectado al retiro |

Las herramientas devuelven un sobre consistente:

```json
{"ok": true, "...": "datos"}
```

o:

```json
{"ok": false, "error": "codigo", "mensaje": "Descripcion util"}
```

## Funcionamiento

Antes de calcular, el agente intenta confirmar:

- El regimen aplicable: Ley 73, Ley 97, ISSSTE 2009, ISSSTE Decimo Transitorio o mixto.
- Edad.
- Semanas cotizadas.
- Salario o saldo requerido.
- Datos adicionales exigidos por la herramienta.

Los casos ISSSTE o mixtos no se calculan si no existe una herramienta especifica; el agente
debe explicar la limitacion y orientar al usuario a verificar con la institucion.

La respuesta debe distinguir hechos confirmados, supuestos, estimaciones y recomendaciones.
No garantiza rendimientos futuros ni presenta estimaciones como cifras legales definitivas.

## Privacidad y seguridad

El runtime redacta antes de enviar el texto al modelo:

- CURP.
- RFC.
- NSS.
- CLABE.
- Tarjetas bancarias.
- Correos electronicos.
- Numeros telefonicos.

El sistema tambien incluye:

- Un guardrail de Amazon Bedrock para PII, temas fuera de alcance e instrucciones internas.
- Un evaluador de alcance basado en Bedrock.
- Reglas para rechazar inversiones personales ajenas al sistema de pensiones.
- Negacion controlada de promesas de rendimiento.

La base SQLite se abre en modo solo lectura. Las herramientas no crean ni modifican el archivo
cuando no existe.

## Configuracion local

Requisitos:

- Python 3.12 o 3.13.
- Node.js 20 o posterior.
- AWS CDK CLI.
- Credenciales AWS configuradas para comandos que consulten o desplieguen recursos.
- Docker para validar o construir la imagen localmente.

Instalar las dependencias CDK:

```bash
cd infra
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install -g aws-cdk
cdk synth
```

Instalar las dependencias del runtime:

```bash
python3 -m pip install -r runtime/requirements.txt
PYTHONPATH=. python3 - <<'PY'
import runtime.agent_app
print("runtime import ok")
PY
```

Variables de entorno relevantes:

| Variable | Uso |
|---|---|
| `AGENT_MODEL_ID` | ID o perfil de inferencia de Bedrock |
| `AWS_REGION` | Region AWS; valor predeterminado `us-east-2` |
| `BASE_PATH` | Ruta a la base SQLite |
| `KB_ID` | Knowledge Base de Bedrock para normatividad |
| `SCOPE_MODEL_ID` | Modelo usado por la evaluacion de alcance |

## RAG con Bedrock Knowledge Bases (solo pruebas)

El agente ya dispone de `buscar_normatividad`: consulta la Knowledge Base indicada por `KB_ID`
y devuelve fragmentos con su ruta S3 y puntuación. El flujo es
`processed_corpus/` → S3 → ingesta de Bedrock → S3 Vectors → herramienta del agente.

La pila `PensionAgentKnowledgeBase` crea un bucket privado para documentos, un índice S3 Vectors
y una Knowledge Base con Titan Text Embeddings V2 (1.024 dimensiones). Bedrock usa el chunking
predeterminado (aproximadamente 300 tokens). Algunas entradas del corpus son documentos largos,
no archivos con un solo chunk. Titan V2 está optimizado para inglés; evalúa la recuperación en
español con preguntas representativas. Almacenar, indexar y consultar genera costes AWS.

**No conectes este corpus a un servicio público todavía.** Hay documentos con fechas anteriores,
afirmaciones no verificadas y archivos sin fuente original verificable; por ejemplo,
`faq_ley_73.md` comienza a mitad de una frase y `ley97.md` contiene requisitos de 2025.
La ruta S3 identifica el archivo cargado, no acredita que el contenido sea oficial ni vigente.
Verifica y corrige fuentes y fechas antes de usarlo con usuarios.

### 1. Crear la infraestructura

Se necesitan credenciales y permisos AWS para CDK, S3, S3 Vectors, IAM y Bedrock en `us-east-2`,
CDK bootstrap ya configurado y acceso al modelo de embeddings. Revisa los costes y el diff antes
de desplegar. Desde la raíz:

```bash
cd infra
source .venv/bin/activate
pip install -r requirements.txt
cdk diff PensionAgentKnowledgeBase
cdk deploy PensionAgentKnowledgeBase
cd ..
```

La pila muestra `CorpusBucketName`, `KnowledgeBaseId` y `DataSourceId`. También puedes obtenerlos
con estos comandos:

```bash
BUCKET=$(aws cloudformation describe-stacks --region us-east-2 --stack-name PensionAgentKnowledgeBase \
  --query 'Stacks[0].Outputs[?OutputKey==`CorpusBucketName`].OutputValue | [0]' --output text)
KB_ID=$(aws cloudformation describe-stacks --region us-east-2 --stack-name PensionAgentKnowledgeBase \
  --query 'Stacks[0].Outputs[?OutputKey==`KnowledgeBaseId`].OutputValue | [0]' --output text)
DATA_SOURCE_ID=$(aws cloudformation describe-stacks --region us-east-2 --stack-name PensionAgentKnowledgeBase \
  --query 'Stacks[0].Outputs[?OutputKey==`DataSourceId`].OutputValue | [0]' --output text)
```

Comprueba que los tres valores no estén vacíos ni sean `None` antes de continuar.

### 2. Cargar e indexar

Desde la raíz del proyecto, copia solo los Markdown y solicita una ingesta:

```bash
aws s3 sync processed_corpus/ "s3://$BUCKET/corpus/" \
  --region us-east-2 --exclude '*' --include '*.md'
JOB_ID=$(aws bedrock-agent start-ingestion-job --region us-east-2 \
  --knowledge-base-id "$KB_ID" --data-source-id "$DATA_SOURCE_ID" \
  --query 'ingestionJob.ingestionJobId' --output text)
```

Consulta el estado hasta que sea `COMPLETE`; revisa `failureReasons` y las estadísticas de
documentos fallidos. Si el trabajo falla o algún archivo no se indexa, corrige el error y vuelve
a iniciar la ingesta antes de probar la búsqueda.

```bash
aws bedrock-agent get-ingestion-job --region us-east-2 \
  --knowledge-base-id "$KB_ID" --data-source-id "$DATA_SOURCE_ID" \
  --ingestion-job-id "$JOB_ID" --output json
```

Cada vez que cambies los archivos, repite la carga y la ingesta. `sync` no borra documentos
remotos que ya no están en la carpeta local; revisa y elimina de S3 los archivos obsoletos
deliberadamente antes de sincronizar la Knowledge Base, si corresponde.

### 3. Probar y conectar

Primero prueba recuperación sin el agente y comprueba que los resultados y las rutas sean los
esperados. Un resultado recuperado no garantiza que su contenido sea correcto.

```bash
aws bedrock-agent-runtime retrieve --region us-east-2 --knowledge-base-id "$KB_ID" \
  --retrieval-query '{"text":"¿Cuál es la diferencia entre Ley 73 y Ley 97?"}' \
  --retrieval-configuration '{"vectorSearchConfiguration":{"numberOfResults":5}}' \
  --query 'retrievalResults[].{texto:content.text,fuente:location.s3Location.uri,puntaje:score}' \
  --output json
```

Para un **runtime de pruebas aislado**, configura la Knowledge Base con el ID obtenido y conserva
el perfil de inferencia del agente:

```bash
cd infra
cdk deploy PensionAgentRuntime \
  -c agent_model_id="<Bedrock inference profile ID>" \
  -c kb_id="$KB_ID"
```

Esta acción modifica la pila `PensionAgentRuntime` del entorno AWS seleccionado: no la ejecutes
contra un runtime público si el corpus aún no ha sido revisado. Poner archivos en S3 no ejecuta
la ingesta ni actualiza automáticamente el agente.

## Pruebas

Ejecutar las pruebas locales desde la raiz:

```bash
PYTHONPATH=. python3 tests/test_tools.py
PYTHONPATH=. python3 tests/test_calculos.py
PYTHONPATH=. python3 evals/test_privacy.py
PYTHONPATH=. python3 -m unittest discover -s tests -p test_session_memory.py -v
infra/.venv/bin/python -m unittest discover -s tests -p test_web_api_stack.py -v
```

Las pruebas actuales cubren:

- Validacion de entradas.
- Calculos Ley 73.
- Bloqueo seguro Ley 97 sin factores verificados.
- Proyecciones de acumulacion.
- Consultas a AFORE.
- Busqueda normativa sin configuracion.
- Redaccion de datos personales.

## Construir el contenedor

```bash
docker build -f runtime/Dockerfile -t pension-agent .
docker run --rm -p 8080:8080 \
  -e AGENT_MODEL_ID="<Bedrock inference profile ID>" \
  -e KB_ID="<Knowledge Base ID opcional>" \
  pension-agent
```

Ejemplo de invocacion local:

```bash
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"prompt":"¿Cuantas semanas necesito para pensionarme?"}'
```

## Desplegar en AWS

Configurar el perfil de inferencia y la Knowledge Base opcional:

```bash
cd infra
source .venv/bin/activate

cdk synth
cdk deploy PensionAgentGuardrail
cdk deploy PensionAgentRuntime \
  -c agent_model_id="<Bedrock inference profile ID>" \
  -c kb_id="<Knowledge Base ID opcional>"
cdk deploy PensionAgentWebApi --exclusively \
  -c agent_model_id="<Bedrock inference profile ID>" \
  -c kb_id="<Knowledge Base ID opcional>"
```

La pila `PensionAgentRuntime` crea:

- Un Runtime de Bedrock AgentCore.
- Un endpoint HTTP.
- Un rol de ejecucion.
- Permisos para invocar modelos y recuperar documentos.
- Variables de configuracion del modelo y Knowledge Base.

CDK despliega la imagen del runtime desde el Dockerfile especificado por el asset
`runtime/Dockerfile`.

## GitHub Actions

El flujo [infra.yml](.github/workflows/infra.yml):

- Sintetiza la infraestructura en pull requests.
- Ejecuta `cdk synth`.
- Usa el rol OIDC `pension-agent-github-deploy` solo desde la rama principal.

La configuracion requiere un GitHub Actions variable:

```text
AWS_DEPLOY_ROLE_ARN
```

El subject OIDC esta limitado al repositorio y rama principal configurados en
`infra/stacks/github_oidc_stack.py`.

## Conexion del chat de Hostinger

### Memoria de sesión

El runtime usa Bedrock AgentCore Memory para guardar eventos de conversación durante 7 días,
sin estrategias de memoria a largo plazo. Cada pestaña genera un identificador aleatorio en
`sessionStorage`; enviarlo permite recuperar los últimos diez intercambios de esa sesión.
Recargar la pestaña conserva el contexto, aunque no restaura los mensajes en pantalla.
Borrar la conversación inicia una sesión nueva; no elimina inmediatamente los eventos de la
sesión anterior, que caducan según la retención de AWS. Cerrar la pestaña descarta el identificador.

El runtime redacta patrones conocidos de datos personales antes de guardar cada pregunta y
respuesta. Esta redacción no detecta todos los datos personales, incluidos nombres, ni elimina
datos financieros: no se debe tratar como anonimización completa. La API combina el ID de
sesión. El ID se genera en cada pestaña y no está asociado a una identidad; cualquiera con el
enlace de la página puede usar el chat, por lo que dos visitantes solo comparten memoria si
envían el mismo identificador de sesión (aleatorio de 128 bits).

### Acceso de prueba

El navegador llama directamente a API Gateway; no usa el antiguo proxy PHP. No hay inicio de
sesión: la API es pública para cualquiera con el enlace. Las rutas GET y POST están abiertas;
OPTIONS está abierto para CORS. La API limita el tráfico a 2 solicitudes por segundo y ráfagas
de 5 por etapa; esto no es un límite estricto de coste ni sustituye monitoreo o controles
adicionales. Se permiten los orígenes `https://chatroll.com.mx` y `http://localhost:8765`.
Solo se deben utilizar datos ficticios durante las pruebas.

Con el runtime ya desplegado, revisa el diff y despliega solo la API sin actualizar el runtime:

```bash
cd infra
source .venv/bin/activate
export AWS_PROFILE=pension
cdk diff PensionAgentWebApi -c agent_model_id=us.amazon.nova-lite-v1:0 -c kb_id=D7RULMWZ0B
cdk deploy PensionAgentWebApi --exclusively \
  -c agent_model_id=us.amazon.nova-lite-v1:0 -c kb_id=D7RULMWZ0B
```

Consulta la salida `WebApiUrl` y ponla en `public_html/chat-config.js`:

```bash
aws cloudformation describe-stacks --region us-east-2 --stack-name PensionAgentWebApi \
  --query 'Stacks[0].Outputs' --output table
```

La URL de API es pública y no es una clave. Nunca incluyas credenciales AWS en el navegador.

Para probar sin cambiar Hostinger, ejecuta desde la raíz:

```bash
cd public_html
python3 -m http.server 8765 --bind 127.0.0.1
```

Abre `http://localhost:8765/chat.html` y envía una pregunta ficticia. Para publicar después de la
aprobación, respalda primero los archivos existentes y copia `chat.html` y `chat-config.js` al
`public_html` del sitio; no despliegues el repositorio entero.
El corpus y el agente siguen siendo solo para pruebas: se han observado respuestas inexactas y
texto interno no deseado. No se deben abrir al público sin corregir y verificar esos problemas,
revisar las fuentes y completar los controles de privacidad, abuso y costes.

## Limitaciones conocidas antes de uso publico

La informacion financiera y legal requiere revision adicional.

| Limite | Estado |
|---|---|
| Factores de anualidad Ley 97 | No verificados con CONSAR |
| Tabla Articulo 167 Ley 73 | Valores secundarios; falta confirmacion primaria |
| Porcentaje por edad Ley 73 | Secundario; falta confirmacion primaria |
| Pension minima garantizada Ley 97 | No implementada |
| Asignaciones familiares Ley 73 | No implementadas |
| Ayuda asistencial Ley 73 | No implementada |
| Tramos de cuota superiores a un salario minimo | Rechazados por falta de verificacion |
| Datos AFORE de la base semilla | Deben actualizarse y verificarse con CONSAR |
| Valores historicos de la base | Deben mantenerse separados de parametros vigentes |

Antes de una respuesta publica, revisar al menos:

- UMA vigente.
- Salario minimo vigente.
- Requisitos de semanas por anio.
- Tabla del Articulo 167.
- Porcentaje por edad aplicable a Ley 73.
- Factores de anualidad publicados por CONSAR.
- Comisiones e IRN vigentes.
- Pension minima garantizada aplicable.

## Estructura

```text
agent/       Redaccion de PII y evaluacion de alcance
data/        Esquema y generacion de datos de referencia
evals/       Evaluaciones locales y pruebas contra AWS
infra/       Aplicacion CDK y stacks
prompts/     Prompt de sistema
runtime/     Contenedor y entrypoint AgentCore
tests/       Pruebas locales de herramientas y calculos
tools/       Herramientas Python del agente
web/         Futuro frontend para Hostinger
```
