# Voucher service

This example shows how to make a simple Voucher service that will send a bitcoin transaction when a voucher is redeemed.

A HTTP POST trigger accepts new requests via the REST API, these requests include the voucher code and the address they
want the bitcoin sent too. 



Instructions:
-------------
* Modify the parameters section in the RedeemVoucher.py script to your needs  
* Run **setup_voucher.py**
* Send a HTTP POST request to the RedeemVoucher endpoint with the voucher code an a bitcoin address

Components:
-----------
* HTTP POST trigger
* python script
* SendTransaction (Send2Single) action

Concurrency safety:
-------------------
Voucher redemption is concurrency-safe: the active-voucher store is locked and each voucher is
claimed atomically before the payout transaction is sent, so a voucher cannot be redeemed twice
even if multiple requests arrive at once. If a voucher is claimed but its payout send fails
definitively, the voucher is atomically restored (idempotently, under the same dedicated lock) to
the active list so it can be retried, and an actionable alert email is sent indicating the voucher
has been restored.
