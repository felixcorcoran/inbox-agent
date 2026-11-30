# 0017. Stripe en modo de prueba, por HTTP plano; el plan lo decide el webhook

Estado: Aceptada. Fecha: 30/11/2026.

## Contexto

El diseño pide un flujo de pago real con un plan gratuito y uno «Pro» que solo sube los límites. La regla de coste cero ([decisión 0002](0002-coste-cero-sin-tarjeta.md)) impide cobrar de verdad, pero Stripe en modo de prueba no pide tarjeta para tener cuenta y se comporta igual que en producción: Checkout, portal del cliente, webhooks firmados.

## Decisión

- **Solo claves `sk_test_`.** Ningún pago es real; la web lo dice al lado del botón y da la tarjeta de prueba 4242 4242 4242 4242.
- **HTTP plano con `httpx`, sin SDK** (`backend/inbox_api/adapters/stripe.py`), como con el modelo ([decisión 0016](0016-el-modelo-por-la-api-compatible-con-openai.md)): cinco llamadas con formulario y la comprobación de la firma (HMAC-SHA256 de `"{t}.{cuerpo}"`, cinco minutos de tolerancia).
- **El precio se crea solo** la primera vez, con una *lookup key* (`inbox_agent_pro_monthly`) y claves de idempotencia; no hay que configurarlo a mano en el panel de Stripe.
- **La vuelta del Checkout no cambia nada.** El plan solo cambia cuando llega un webhook firmado (`checkout.session.completed` y `customer.subscription.*`). La página de ajustes consulta cada dos segundos hasta que lo ve.
- **Cada evento se apunta antes de aplicarlo** (`stripe_events`, en la misma transacción): un reenvío de Stripe no cambia nada.
- **El negocio se encuentra por su id**, que viaja en `client_reference_id` y en los metadatos de la suscripción, o por el cliente de Stripe. La escritura va por funciones `security definer` pequeñas (`set_stripe_customer`, `apply_subscription`, `record_stripe_event`); el rol de la aplicación solo puede leer `subscriptions`.
- **Pro si el estado es `active`, `trialing` o `past_due`**; cualquier otro, o la baja, vuelve al plan gratuito. Los negocios de prueba de `/demo` no pueden pagar.

## Consecuencias

- Las pruebas usan un Stripe falso con `httpx.MockTransport` y firman los webhooks con la misma función; no hace falta red ni cuenta.
- Sin `STRIPE_SECRET_KEY` la sección Plan no aparece; sin `STRIPE_WEBHOOK_SECRET` el webhook responde 404.
- Si un webhook se pierde, Stripe lo reintenta durante días; no hay sincronización periódica.

## Alternativas descartadas

- **SDK oficial de Stripe**: más peso en el arranque en frío para cinco llamadas.
- **Activar Pro al volver del Checkout**: la URL de vuelta la puede abrir cualquiera; solo el webhook está firmado.
- **Stripe Billing con *entitlements***: más configuración en el panel para un único límite.
