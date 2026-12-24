# TelcoDemo Fraud Protection Playbook

Internal reference for TelcoDemo's fraud protection agents. Use it to identify scam patterns, explain them to customers and choose the right protective actions.

## Golden rules for customers

1. TelcoDemo, banks and government entities will never ask for one-time codes (OTP), passwords, PINs or full card numbers by phone, SMS or WhatsApp.
2. If someone calls claiming to be your bank, hang up and call the number on the back of your card.
3. Never install apps or share your screen at the request of an unknown caller.
4. A sudden loss of signal on your phone can mean someone has taken over your number with a SIM swap. Contact TelcoDemo immediately.

## Scam patterns

### 1. Fake bank call ("falso banco")
- **How it works:** the scammer calls pretending to be the bank's security team, says there is a suspicious transaction and asks the customer to "confirm" a code sent by SMS. That code is actually the bank's OTP to authorize a transfer or a new device.
- **Common phrases:** "We detected a suspicious purchase", "To cancel it, read me the code you just received", "Don't hang up or the purchase will go through".
- **Often combined with:** a SIM swap request, so the scammer receives future bank codes.
- **Actions:** check fraud signals, block any SIM swap or port-out, create a fraud case, advise the customer to call their bank's official number and change their online banking password.

### 2. SIM swap fraud
- **How it works:** the scammer requests a replacement SIM in the victim's name (in store or online) to take control of the number and receive bank OTPs.
- **Warning signs:** a SIM swap request the customer did not make, sudden loss of signal, messages about a new SIM.
- **Actions:** block the SIM swap immediately, create a high-risk fraud case, recommend enabling Scam Shield's SIM swap lock.

### 3. Fake relative in trouble ("el familiar en problemas")
- **How it works:** someone calls or writes pretending to be a relative or a friend who is in trouble (accident, arrest, lost phone) and asks for an urgent transfer.
- **Common phrases:** "Mom, it's me, I lost my phone, this is my new number", "Don't tell anyone, just send the money now".
- **Actions:** advise calling the relative on their known number, create a fraud case with the scammer's number so it can be reported.

### 4. Fake prize or refund ("premio falso")
- **How it works:** the customer is told they won a prize or are owed a refund from TelcoDemo, and must pay a fee or share card details to receive it.
- **Actions:** confirm TelcoDemo runs no such promotion, create a fraud case, report the number.

### 5. Fake TelcoDemo technician
- **How it works:** the scammer claims to be TelcoDemo support and asks the customer to install a remote-access app or dial a code that forwards their calls.
- **Actions:** advise uninstalling any app installed during the call, check for call forwarding, create a fraud case.

## Risk levels

| Risk level | When | What to do |
|------------|------|------------|
| High | SIM swap or port-out request the customer did not make, or money already lost | Block immediately, create a case, transfer to a human specialist if money was lost |
| Medium | Customer shared personal data or a code, but no account change detected | Create a case, advise bank contact and password changes |
| Low | Suspicious call only, customer shared nothing | Create a case for the record, give safety tips |

## Scam Shield subscription

- **What it includes:** real-time alerts when a call matches known scam patterns, a SIM swap lock that blocks any SIM change unless the customer confirms in a TelcoDemo store with ID, and priority access to the fraud team.
- **Price:** 6,900 Colombian pesos per month, added to the monthly bill. The first month is free.
- **How to cancel:** anytime, by calling TelcoDemo or in the TelcoDemo app, with no penalty.

## Case numbers

Fraud cases use the format FR-XXXX. Customers receive the case number by SMS.

## SIM change alerts

- TelcoDemo sends an SMS every time someone requests a SIM replacement or a number port on a line.
- The request stays ON HOLD for 30 minutes so the line owner can stop it by calling the fraud line.
- If the customer did not make the request, the agent blocks it, opens a high-risk case and the customer keeps using their current SIM with no change.
- The SMS never includes a link and never asks for codes. A "SIM change" message with a link is itself a scam.
