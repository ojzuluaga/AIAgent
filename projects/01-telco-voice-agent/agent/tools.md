# Tools to configure in ElevenLabs

In the agent's **Tools** section, add three **Webhook** tools. Replace `https://YOUR-BACKEND-URL` with the URL your backend gets when you deploy it (for example `https://telcodemo-tools.onrender.com`).

If you set `TOOLS_API_KEY` on the backend, add a request header `X-API-Key` with that same value to every tool.

## 1. lookup_customer

- **Description:** Looks up a TelcoDemo customer by ID document (cédula) or phone line. Use it as soon as the caller gives either one. Returns the plan, status, balance, data left and a ready-to-say summary.
- **Method / URL:** `POST https://YOUR-BACKEND-URL/tools/lookup_customer`
- **Body parameters:**
  - `document_id` (string, optional): the customer's cédula, digits only.
  - `line` (string, optional): the 10-digit phone line, digits only.

## 2. create_ticket

- **Description:** Opens a fault ticket for an identified customer. Use it when the caller reports a problem with the service or the bill.
- **Method / URL:** `POST https://YOUR-BACKEND-URL/tools/create_ticket`
- **Body parameters:**
  - `document_id` or `line` (string): same customer identifier used in lookup_customer.
  - `issue_type` (string, enum): `sin_senal`, `internet_lento`, `facturacion` or `otro`.
  - `description` (string, required): the problem in the customer's words.

## 3. ticket_status

- **Description:** Returns the status of an existing ticket. Use it when the caller asks about a case number.
- **Method / URL:** `POST https://YOUR-BACKEND-URL/tools/ticket_status`
- **Body parameters:**
  - `ticket_id` (string, required): the case number, for example `TD-1001`.

## Transfer to a human

Enable the agent's built-in **transfer to number** (or **transfer to agent**) system tool and set the destination to your own phone number for the demo. The system prompt already tells the agent when to use it.
