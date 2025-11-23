from db_utils import PROD_DB_PATH, get_tables, create_table_like_prod


def main():
    tables = get_tables(PROD_DB_PATH)
    for t in tables:
        create_table_like_prod(t)
        print(f"Created Stage table {t} (if not existing).")


if __name__ == "__main__":
    main()
