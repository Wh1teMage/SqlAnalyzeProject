import hmac
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESSIV


def create_aes_siv_cipher():
    key = AESSIV.generate_key(bit_length=512)
    return AESSIV(key)


class OrderEncryption:
    def __init__(self):
        self.deterministic_cipher = create_aes_siv_cipher()
        self.randomized_ciphers = {
            "rand": create_aes_siv_cipher(),
            "tag": create_aes_siv_cipher(),
        }
        self.search_key = secrets.token_bytes(32)

    def encrypt_deterministically(self, code):
        return self.deterministic_cipher.encrypt(code.encode("ascii"), None)

    def calculate_search_tag(self, code):
        return hmac.digest(self.search_key, code.encode("ascii"), "sha256")

    def prepare_order_for_storage(self, method, order_id, code):
        if method == "plain":
            return order_id, code

        if method == "det":
            return order_id, self.encrypt_deterministically(code)

        cipher = self.randomized_ciphers[method]
        nonce = secrets.token_bytes(16)
        ciphertext = cipher.encrypt(code.encode("ascii"), [nonce])

        if method == "tag":
            return order_id, ciphertext, nonce, self.calculate_search_tag(code)

        return order_id, ciphertext, nonce

    def prepare_search_parameters(self, method, code):
        if method == "plain":
            return (code,)
        if method == "det":
            return (self.encrypt_deterministically(code),)
        if method == "tag":
            return (self.calculate_search_tag(code),)
        if method == "rand":
            return ()
        raise ValueError(f"Unknown search method: {method}")

    def find_matching_order_ids(self, method, code, rows):
        matching_ids = []
        expected_code = code.encode("ascii")

        if method == "plain":
            for order_id, stored_code in rows:
                if stored_code == code:
                    matching_ids.append(order_id)
            return matching_ids

        if method == "det":
            for order_id, ciphertext in rows:
                decrypted = self.deterministic_cipher.decrypt(ciphertext, None)
                if decrypted == expected_code:
                    matching_ids.append(order_id)
            return matching_ids

        cipher = self.randomized_ciphers[method]
        for order_id, ciphertext, nonce in rows:
            if cipher.decrypt(ciphertext, [nonce]) == expected_code:
                matching_ids.append(order_id)
        return matching_ids
