# Super Wordlist Generator

A high-performance, memory-efficient, and feature-rich wordlist generator written in Python.

## Features

- **Massive Scale**: Uses a streaming architecture and multiprocessing to generate gigabytes of password candidates without crashing memory.
- **Deep Patterns**:
    - **Leet Speak**: Deterministic generation of leet speak variations (e.g., `pass` -> `p455`, `p@$$`).
    - **Multi-Word**: Combines base words with separators (e.g., `admin_user`, `user-admin`).
    - **Keyboard Walks**: Appends common walks like `qwerty`, `asdfgh`.
    - **Dates**: Appends current year/date patterns.
    - **Case Variants**: Random/Alternating case (`PaSsWoRd`) and standard variants.
- **Parallel Processing**: Automatically utilizes all CPU cores to speed up generation.

## Usage

```bash
python3 super_wordlist.py --bases <word1> <word2> ... --output <file.txt> [options]
```

### Examples

**Basic Usage:**
```bash
python3 super_wordlist.py --bases admin password --output list.txt
```

**Advanced Usage (The "Kitchen Sink"):**
```bash
python3 super_wordlist.py --bases admin user --start 1 --end 100 --symbols @ # $ \
      --prefixes super my --suffixes !123 2025 --punctuation ! ? . \
      --leet --random_case --reverse --double --date --keyboard --multi_word \
      --output comprehensive_list.txt
```

### Options

| Flag | Description |
|------|-------------|
| `--bases` | List of base words to use as seeds. |
| `--output` | Path to save the generated wordlist. |
| `--start` / `--end` | Range of numbers to append (default 1-100). |
| `--pad` | Pad numbers with zeros (e.g., `01`, `001`). |
| `--leet` | Enable Leet Speak substitutions. |
| `--random_case` | Enable random/alternating capitalization. |
| `--multi_word` | Combine base words (permutations). |
| `--parallel` | Enable/Disable multi-core processing (default: True). |

## Requirements

- Python 3.6+
- No external dependencies (uses standard library).

## License

Open Source.
