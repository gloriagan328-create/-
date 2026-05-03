"""Safe smoke tests for sheep-code helpers.

generate_code normally increments the persistent DB counter. This test stubs
next_id so it can validate formatting without changing ranch.db.
"""

import sheep_code


def main():
    original_next_id = sheep_code.next_id
    try:
        sheep_code.next_id = lambda: "0001"
        code = sheep_code.generate_code("male", "white", "B1")
        assert code == "SHEEP-M-0001-WH-B1", code

        grade = sheep_code.random_grade()
        assert grade in sheep_code.GRADES, grade

        price = sheep_code.calc_sell_price("white", "B2")
        assert price > 0, price
    finally:
        sheep_code.next_id = original_next_id

    print("sheep_code smoke test OK")


if __name__ == "__main__":
    main()
