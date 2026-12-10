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
- Una pagina futura desplegada en un dominio gestionado por Hostinger.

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
| Interfaz web | Pendiente |
| Integracion con Hostinger | Pendiente |

## Arquitectura

```text
Hostinger / pagina web
          |
          | HTTP
          v
Bedrock AgentCore Runtime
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

## Pruebas

Ejecutar las pruebas locales desde la raiz:

```bash
PYTHONPATH=. python3 tests/test_tools.py
PYTHONPATH=. python3 tests/test_calculos.py
PYTHONPATH=. python3 evals/test_privacy.py
PYTHONPATH=. python3 -m unittest discover -s tests -p test_session_memory.py -v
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
cdk deploy PensionAgentWebApi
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

## Integracion con Hostinger

La aplicacion web todavia no esta implementada. La integracion prevista sera:

1. Crear o seleccionar la pagina Hostinger del dominio.
2. Crear una interfaz de chat HTTP o WebSocket.
3. Exponer el runtime de AgentCore mediante HTTPS.
4. Restringir origenes permitidos con CORS y autenticacion donde corresponda.
5. Mantener secretos fuera del JavaScript del navegador.
6. Configurar DNS y certificados SSL en el dominio.
7. Probar el chat desde el dominio antes de publicar.

Recomendacion de red:

- Hostinger puede servir la interfaz web.
- El agente puede permanecer en AWS AgentCore.
- El navegador debe llamar a una API propia o un endpoint autorizado, no el runtime con claves AWS.
- El dominio publico debe usar HTTPS y la menor superficie de acceso posible.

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
datos financieros: no se debe tratar como anonimización completa. El identificador de sesión es
un secreto de acceso a esa conversación: cualquiera que lo conozca puede usar su contexto; no
equivale a autenticación. Antes de abrir el servicio al público se necesitan controles de acceso,
abuso, costes y políticas de privacidad adecuados.

La memoria se crea en `PensionAgentRuntime` y su ID se entrega mediante `MEMORY_ID`. Se requiere
desplegar esa pila y actualizar el frontend y el proxy antes de usarla; las solicitudes antiguas
sin `session_id` se rechazan. No se envía historial desde el navegador.

Para desplegar los cambios en AWS, conserva los valores de modelo y Knowledge Base que usa tu
entorno (omite `kb_id` solo si no utilizas una):

```bash
cd infra
source .venv/bin/activate
cdk deploy PensionAgentRuntime PensionAgentWebApi \
  -c agent_model_id="<Bedrock inference profile ID>" \
  -c kb_id="<Knowledge Base ID>"
```

Después publica `public_html/chat.html` y `public_html/api/chat.php` en Hostinger. El despliegue
necesita credenciales AWS, Docker y la configuración del proxy descrita a continuación.

El chat `public_html/chat.html` usa un proxy PHP en `public_html/api/chat.php`. El navegador no
recibe claves AWS ni llama directamente al modelo.

En Hostinger, configura estas variables de entorno para el PHP del sitio:

```text
AGENT_API_URL=https://<api-id>.execute-api.us-east-2.amazonaws.com/prod
ROLLBOT_ALLOWED_ORIGIN=https://<tu-dominio>
AGENT_API_KEY=<opcional>
```

`AGENT_API_URL` es el valor de salida `WebApiUrl` de la pila `PensionAgentWebApi`. 
Obténlo desde AWS:

```bash
cd infra
source .venv/bin/activate
cdk deploy PensionAgentWebApi
aws cloudformation describe-stacks \
  --region us-east-2 \
  --stack-name PensionAgentWebApi \
  --query 'Stacks[0].Outputs[?OutputKey==`WebApiUrl`].OutputValue' \
  --output text
```

No uses una ARN de AgentCore, una URL `http://localhost`, ni una URL directa de Ollama.

No publiques `AGENT_API_KEY` en HTML o JavaScript. Guardala como variable privada de servidor.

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
