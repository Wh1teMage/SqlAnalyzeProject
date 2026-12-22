"""The client retains all keys. Different tables use independent keys."""
import hmac
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESSIV


class Client:
    def __init__(self):
        # AES-256-SIV uses a 512-bit composite key (RFC 5297).
        self._det = AESSIV(AESSIV.generate_key(bit_length=512))
        self._random = {m: AESSIV(AESSIV.generate_key(bit_length=512))
                        for m in ("rand", "tag")}
        self._token_key = secrets.token_bytes(32)

    def deterministic(self, code: bytes) -> bytes:
        return self._det.encrypt(code, None)

    def token(self, code: bytes) -> bytes:
        return hmac.digest(self._token_key, code, "sha256")

    def encode(self, method, order_id, code):
        if method == "plain":
            return order_id, code
        raw = code.encode("ascii")
        if method == "det":
            return order_id, self.deterministic(raw)
        nonce = secrets.token_bytes(16)
        # In AESSIV the last item of associated data carries the nonce.
        ct = self._random[method].encrypt(raw, [nonce])
        row = (order_id, ct, nonce)
        return row + (self.token(raw),) if method == "tag" else row

    def parameter(self, method, code):
        if method == "plain":
            return (code,)
        if method == "det":
            return (self.deterministic(code.encode("ascii")),)
        if method == "tag":
            return (self.token(code.encode("ascii")),)
        if method == "rand":
            return ()
        raise ValueError(method)

    def matching_ids(self, method, code, rows):
        # Every candidate is authenticated and checked, including HMAC hits.
        if method == "plain":
            return [i for i, value in rows if value == code]
        raw = code.encode("ascii")
        if method == "det":
            decrypt = self._det.decrypt
            return [i for i, ct in rows if decrypt(ct, None) == raw]
        decrypt = self._random[method].decrypt
        return [i for i, ct, nonce in rows if decrypt(ct, [nonce]) == raw]
