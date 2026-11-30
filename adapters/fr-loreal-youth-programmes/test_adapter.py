"""Collect both official L’Oréal programme overviews without publication."""
import json
import os
import adapter


def main():
    if os.environ.get('DATA_SOURCE_TOKEN'):
        raise RuntimeError('The native test refuses a publication credential')
    records = adapter.collect()
    adapter.validate_records(records)
    print(json.dumps(records, ensure_ascii=False))


if __name__ == '__main__':
    main()
