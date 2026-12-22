import random

SEARCH_CASES = {"rare": "C017", "common": "C042", "missing": "C099"}


def generate_orders(size, seed):
    if size < 20:
        raise ValueError("Use at least 20 orders.")

    generator = random.Random(seed)
    common_code = SEARCH_CASES["common"]
    first_three = [common_code, SEARCH_CASES["rare"], common_code]
    common_count = size // 10
    remaining_codes = [common_code] * (common_count - 2)

    for _ in range(size - common_count - 1):
        customer_number = generator.randrange(1000)
        remaining_codes.append(f"B{customer_number:03d}")

    generator.shuffle(remaining_codes)
    return list(enumerate(first_three + remaining_codes, start=101))
