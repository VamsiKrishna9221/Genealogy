"""Mock data generators used by the API for quality metrics and dashboard."""
import random
import hashlib


def generate_mock_deviations(batch_no: str) -> int:
    seed = int(hashlib.md5(batch_no.encode()).hexdigest()[:8], 16)
    random.seed(seed)
    return random.choices([0, 1, 2, 3, 4, 5], weights=[50, 30, 10, 5, 3, 2])[0]


def generate_mock_capas(batch_no: str) -> int:
    seed = int(hashlib.md5(f"{batch_no}_capa".encode()).hexdigest()[:8], 16)
    random.seed(seed)
    return random.choices([0, 1, 2, 3], weights=[70, 20, 7, 3])[0]


def generate_mock_recalls(batch_no: str) -> int:
    seed = int(hashlib.md5(f"{batch_no}_recall".encode()).hexdigest()[:8], 16)
    random.seed(seed)
    return random.choices([0, 1], weights=[98, 2])[0]


def generate_mock_change_controls(batch_no: str) -> int:
    seed = int(hashlib.md5(f"{batch_no}_cc".encode()).hexdigest()[:8], 16)
    random.seed(seed)
    return random.choices([0, 1, 2, 3, 4], weights=[40, 30, 15, 10, 5])[0]


def generate_mock_test_results(batch_no: str, product_code: str) -> dict:
    product_seed = int(hashlib.md5(str(product_code).encode()).hexdigest()[:8], 16)
    random.seed(product_seed)
    total_tests = random.randint(45, 55)
    batch_seed = int(hashlib.md5(f"{batch_no}_tests".encode()).hexdigest()[:8], 16)
    random.seed(batch_seed)
    if random.random() < 0.85:
        pass_rate = random.uniform(94.0, 99.5)
    else:
        pass_rate = random.uniform(75.0, 93.0)
    passed_tests = int((pass_rate / 100.0) * total_tests)
    actual_pass_rate = (passed_tests / total_tests * 100.0) if total_tests > 0 else 0.0
    return {
        'total_tests': total_tests,
        'passed_tests': passed_tests,
        'pass_rate': round(actual_pass_rate, 1)
    }
