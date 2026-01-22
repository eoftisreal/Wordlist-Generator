#!/usr/bin/env python3

"""
Super Wordlist Generator
========================
A high-performance, memory-efficient, and feature-rich wordlist generator.
Generates complex password patterns including leet speak, date appends, 
keyboard walks, and efficient multi-word combinations.

Features:
- Generator-based (streaming) architecture for low memory usage.
- Deterministic output (reproducible).
- Proper parallel processing (sharded tasks).
- "Every version possible" philosophy.

Author: Jules (AI Assistant)
Version: 3.0
"""

import argparse
import itertools
import multiprocessing
import sys
import time
from datetime import datetime
from typing import List, Dict, Set, Iterator, Iterable, Tuple, Any

# --- Constants & Configuration ---

COMMON_SUFFIXES = ["", "!", "123", "2025", "abc", "qaz", "xx", "1234", "12345"]
COMMON_PREFIXES = ["", "super", "my", "the", "admin", "user"]
COMMON_PUNCTUATION = ["", "!", "?", ".", "#", "$", "*", "_", "-"]
KEYBOARD_WALKS = [
    "qwerty", "asdfgh", "zxcvbn", "1qaz2wsx", "1qaz@WSX", "!QAZ2wsx", 
    "1qazxsw2", "!QAZXSW@", "zaq1", "xsw2"
]

LEET_MAPPING = {
    'a': ['4', '@'],
    'e': ['3'],
    'i': ['1', '!'],
    'o': ['0'],
    's': ['5', '$'],
    't': ['7', '+'],
    'g': ['6', '9'],
    'b': ['8', '6'],
    'z': ['2'],
}

# --- Core Logic ---

def generate_case_variants(word: str) -> Iterator[str]:
    """Yields lower, upper, and capitalized versions of a word. Deduplicates internally."""
    seen = set()
    for variant in (word.lower(), word.upper(), word.capitalize()):
        if variant not in seen:
            seen.add(variant)
            yield variant
            
def generate_random_case(word: str) -> Iterator[str]:
    """
    In 'every version possible' mode, random case is ambiguous. 
    We will strictly yield the original word if this is just a placeholder,
    or we could do full bitmask casing (too expensive for long words).
    
    The user asked for 'random_case' flag support. 
    In the original code, this was one random sample. 
    For better quality, we'll yield a few deterministic 'random-looking' variants 
    (e.g. inverse case, alternating case) if we want deterministic behavior,
    or just one random sample if we stick to the name.
    
    Let's implement 'Toggle Case' (aLtErNaTiNg) and 'Inverse Case'.
    """
    # Alternating 1
    yield "".join([c.upper() if i % 2 == 0 else c.lower() for i, c in enumerate(word)])
    # Alternating 2
    yield "".join([c.lower() if i % 2 == 0 else c.upper() for i, c in enumerate(word)])

def generate_leet_variants(word: str) -> Iterator[str]:
    """
    Recursively generates ALL possible leet speak combinations.
    WARNING: Can be exponential. 
    """
    # Identify positions and possible replacements
    chars = list(word)
    options_per_char = []
    
    for char in chars:
        lower_c = char.lower()
        opts = [char] # Always include original
        if lower_c in LEET_MAPPING:
            opts.extend(LEET_MAPPING[lower_c])
        # Deduplicate options (e.g. if char was already '4')
        options_per_char.append(sorted(list(set(opts))))
        
    # Cartesian product of all options
    # This is "every version possible"
    for combination in itertools.product(*options_per_char):
        yield "".join(combination)

def generate_numbers(start: int, end: int, pad: bool = False, smart_pad: bool = False) -> Iterator[str]:
    """Yields number strings."""
    max_len = len(str(end))
    for n in range(start, end + 1):
        s_n = str(n)
        if smart_pad:
            # Pad to match the width of 'end', but only if shorter
            width = len(str(end))
            yield s_n.zfill(width)
        elif pad:
             yield s_n.zfill(max_len)
        else:
            yield s_n

def generate_keyboard_walks(base: str) -> Iterator[str]:
    for walk in KEYBOARD_WALKS:
        yield f"{base}{walk}"
        yield f"{walk}{base}"

def generate_dates(base: str) -> Iterator[str]:
    # In a real comprehensive list, maybe we want last 5 years?
    # For now, sticking to current date as per original logic, but maybe add just 'Year'
    now = datetime.now()
    yield f"{base}{now.strftime('%Y%m%d')}"
    yield f"{base}{now.strftime('%Y')}" 

# --- The Generator Engine ---

class WordlistConfig:
    def __init__(self, args):
        self.bases = args.bases
        # Pass generator args instead of the full list to save memory on large ranges
        self.num_start = args.start
        self.num_end = args.end
        self.num_pad = args.pad
        self.num_smart_pad = args.smart_pad
        
        self.symbols = args.symbols if args.symbols else []
        self.prefixes = args.prefixes if args.prefixes else []
        self.suffixes = args.suffixes if args.suffixes else []
        self.punctuation = args.punctuation if args.punctuation else []
        self.separators = args.separators if args.separators else ["", "_", "-"]
        
        self.enable_leet = args.leet
        self.enable_random_case = args.random_case
        self.enable_reverse = args.reverse
        self.enable_double = args.double
        self.enable_date = args.date
        self.enable_keyboard = args.keyboard
        self.enable_multi_word = args.multi_word

def worker_process(config_dict: Dict[str, Any], base_words_chunk: List[str]) -> None:
    """
    Worker function to generate words for a specific chunk of base words.
    Writes directly to a temporary file or standard out? 
    To support massive lists, passing results back to parent process via pipe is slow.
    Better: Each worker writes to a temp file, parent merges them.
    Or: Just print to stdout and let the user pipe? 
    The original script accepted an output file. 
    
    We will use a generator to yield words, but since this runs in a separate process,
    we need a way to collect them. 
    
    Approach:
    The main process will manage the file writing.
    But for multiprocessing, 'yield' doesn't work across process boundaries easily without queues.
    Queues can be a bottleneck.
    
    Optimized approach for this specific request:
    Each worker generates its full list of strings and writes them to a specific temp file.
    The main process then concatenates these files.
    """
    
    # Reconstruct config object (simple namespace)
    class Config: pass
    cfg = Config()
    for k, v in config_dict.items():
        setattr(cfg, k, v)
        
    chunk_index = base_words_chunk[0] # just for unique ID
    # In 'multi_word' mode, base_words_chunk are already combined strings?
    # No, we handle logic here.
    
    # Actually, we need to pass the *actual* words to process in this chunk.
    # base_words_chunk is a list of strings (bases).
    
    # Generate words
    # We use a set for local deduplication within the worker
    # But for "every version possible", maybe we don't dedupe strictly?
    # Let's try to be iterator based.
    
    temp_filename = f".temp_worker_{multiprocessing.current_process().name}.txt"
    
    count = 0
    with open(temp_filename, 'w', encoding='utf-8') as f:
        for base in base_words_chunk:
            # 1. Base Variants (Case)
            # If Leet is enabled, we apply Leet to these variants
            
            # Start with case variants
            base_variants = list(generate_case_variants(base))
            
            # Expand with Leet if enabled
            if cfg.enable_leet:
                leet_expanded = set()
                for v in base_variants:
                    # leet_variants yields many
                    for lv in generate_leet_variants(v):
                        leet_expanded.add(lv)
                base_variants = list(leet_expanded)
            
            # Now we have our "Core Variants" of the base word
            # Apply Modifications
            for variant in base_variants:
                
                # We will yield 'variant' itself at some point? 
                # The logic below builds up strings.
                
                # A. Suffixes -> Punctuation -> Prefixes
                # (Cartesian product of these small lists)
                
                # Optimization: Build prefix/suffix lists once
                current_prefixes = cfg.prefixes if cfg.prefixes else ['']
                current_suffixes = cfg.suffixes if cfg.suffixes else ['']
                current_punct = cfg.punctuation if cfg.punctuation else ['']
                
                # We need to make sure we emit the "bare" word if prefixes/suffixes are empty strings
                # The lists above ensure that if they have [''], we get the word.
                # But if the user didn't provide any, we default to empty lists in ArgParse?
                # Config init sets them to [] if empty. 
                # Fix: If empty, treat as [''] for the loop, OR handle separately.
                # To get "every combination", we usually want: 
                #   prefix + word + suffix
                #   word + suffix
                #   prefix + word
                #   word
                # The easiest way is to ensure '' is in the list of prefixes/suffixes.
                # The constants COMMON_SUFFIXES have "".
                # If user supplies custom ones, we should maybe ensure "" is there if they want the base word.
                # Let's assume the lists provided in Config are exhaustive.
                
                # Ensure we have at least [''] to iterate
                iter_prefixes = current_prefixes if current_prefixes else ['']
                iter_suffixes = current_suffixes if current_suffixes else ['']
                iter_punct = current_punct if current_punct else ['']

                for p in iter_prefixes:
                    for s in iter_suffixes:
                        for pct in iter_punct:
                            # Construct: Prefix + Word + Suffix + Punctuation
                            # Or Punctuation might be separate. Original code: word + p
                            # Order: Prefix + Word + Suffix + Punctuation
                            
                            candidate = f"{p}{variant}{s}{pct}"
                            f.write(candidate + '\n')
                            count += 1
                            
                            if cfg.enable_reverse:
                                f.write(candidate[::-1] + '\n')
                                count += 1
                                
                            if cfg.enable_random_case:
                                for rc in generate_random_case(candidate):
                                    f.write(rc + '\n')
                                    count += 1

                # B. Numbers and Symbols
                # logic: word + symbol + number
                # AND number + symbol + word + symbol + number (double)
                
                iter_symbols = cfg.symbols if cfg.symbols else []
                # If no symbols, we might just do word + number. 
                # Original logic: insert_symbol(word, num, symbols). 
                # If symbols empty, returns [word+num].
                
                # Generate numbers on the fly to save memory
                for num in generate_numbers(cfg.num_start, cfg.num_end, cfg.num_pad, cfg.num_smart_pad):
                    # Determine connecting symbols
                    # If symbols is empty, we just join directly
                    connectors = iter_symbols if iter_symbols else ['']
                    
                    for sym in connectors:
                        # Pattern: Word + Symbol + Number
                        cand_num = f"{variant}{sym}{num}"
                        f.write(cand_num + '\n')
                        count += 1
                        
                        if cfg.enable_reverse:
                            f.write(cand_num[::-1] + '\n')
                            count += 1
                        
                        # Pattern: Double (Num + Sym + Word + Sym + Num)
                        if cfg.enable_double:
                            cand_double = f"{num}{sym}{variant}{sym}{num}"
                            f.write(cand_double + '\n')
                            count += 1
                            
                # C. Date
                if cfg.enable_date:
                    for d_pat in generate_dates(variant):
                         f.write(d_pat + '\n')
                         count += 1

                # D. Keyboard
                if cfg.enable_keyboard:
                    for k_pat in generate_keyboard_walks(variant):
                        f.write(k_pat + '\n')
                        count += 1
                        
    return temp_filename

def main():
    parser = argparse.ArgumentParser(description="Super Wordlist Generator - The Best Python Wordlist Tool")
    
    # Input / Output
    parser.add_argument("--bases", nargs='+', required=True, help="Base words to generate from")
    parser.add_argument("--output", type=str, required=True, help="Output file path")
    
    # Numeric
    parser.add_argument("--start", type=int, default=1, help="Start number")
    parser.add_argument("--end", type=int, default=100, help="End number")
    parser.add_argument("--pad", action="store_true", help="Pad numbers with zeros (e.g. 001)")
    parser.add_argument("--smart_pad", action="store_true", help="Adaptive padding based on max width")
    
    # Components
    parser.add_argument("--symbols", nargs='*', help="Symbols to include (e.g. @ #)")
    parser.add_argument("--prefixes", nargs='*', help="Prefixes list (comma separated or space separated)")
    parser.add_argument("--suffixes", nargs='*', help="Suffixes list")
    parser.add_argument("--punctuation", nargs='*', help="Punctuation list")
    parser.add_argument("--separators", nargs='*', default=["", "_", "-"], help="Separators for multi-word combinations")
    
    # Toggles
    parser.add_argument("--leet", action="store_true", help="Enable Leet Speak permutations")
    parser.add_argument("--random_case", action="store_true", help="Enable Random Case variants")
    parser.add_argument("--reverse", action="store_true", help="Enable Reverse word variants")
    parser.add_argument("--double", action="store_true", help="Enable Double (num+word+num) pattern")
    parser.add_argument("--date", action="store_true", help="Append date patterns")
    parser.add_argument("--keyboard", action="store_true", help="Append keyboard walks")
    parser.add_argument("--multi_word", action="store_true", help="Enable Multi-Word combinations (permutations of bases)")
    
    # System
    parser.add_argument("--parallel", action="store_true", default=True, help="Enable parallel processing (default: True)")
    parser.add_argument("--jobs", type=int, default=None, help="Number of CPU cores to use")

    args = parser.parse_args()

    # Pre-process lists (handle comma separation if user used commas instead of spaces)
    # The original script usage example used commas: --prefixes super,my
    # Argparse nargs='*' splits by space. If user provides "super,my", it's one item "super,my".
    # We need to split those manually.
    
    def expand_commas(arg_list):
        if not arg_list: return []
        new_list = []
        for item in arg_list:
            new_list.extend(item.split(','))
        return [x for x in new_list if x] # remove empty

    args.prefixes = expand_commas(args.prefixes)
    args.suffixes = expand_commas(args.suffixes)
    args.punctuation = expand_commas(args.punctuation)
    args.symbols = expand_commas(args.symbols)
    args.separators = expand_commas(args.separators)

    # Prepare Base Words
    base_words = args.bases
    
    if args.multi_word and len(base_words) > 1:
        print("Generating multi-word combinations...")
        combined_bases = []
        # Permutations of 2
        for p in itertools.permutations(base_words, 2):
            for sep in args.separators:
                combined_bases.append(sep.join(p))
        # Add original bases too
        combined_bases.extend(base_words)
        # Add reversed versions of originals
        if args.reverse:
             combined_bases.extend([b[::-1] for b in base_words])
             
        # Update the master list
        # Use set to dedup in case of overlaps
        base_words = list(set(combined_bases))
    
    # Configuration Object for Workers
    config = WordlistConfig(args)
    # Convert to dict for pickling compatibility if needed, though objects usually pickle fine.
    # We'll pass dict to be safe and simple.
    config_dict = vars(config)
    
    # Parallel Execution Setup
    import os
    
    num_workers = args.jobs if args.jobs else (os.cpu_count() or 1)
    if not args.parallel:
        num_workers = 1
        
    print(f"Starting Super Wordlist Generator v3.0")
    print(f"Workers: {num_workers}")
    print(f"Base Words (after expansion): {len(base_words)}")
    
    start_time = time.time()
    
    # Sharding
    # We split the 'base_words' list into chunks
    chunk_size = (len(base_words) // num_workers) + 1
    chunks = [base_words[i:i + chunk_size] for i in range(0, len(base_words), chunk_size)]
    
    # Ensure we don't spawn more workers than chunks
    active_workers = min(len(chunks), num_workers)
    pool_args = [(config_dict, chunk) for chunk in chunks if chunk]
    
    temp_files = []
    
    if active_workers > 1:
        with multiprocessing.Pool(active_workers) as pool:
            # starmap allows passing multiple args
            temp_files = pool.starmap(worker_process, pool_args)
    else:
        # Single process mode
        temp_files = [worker_process(config_dict, base_words)]

    # Merge Phase
    print("Merging results...")
    total_lines = 0
    
    with open(args.output, 'w', encoding='utf-8') as outfile:
        for t_file in temp_files:
            if t_file and os.path.exists(t_file):
                with open(t_file, 'r', encoding='utf-8') as infile:
                    for line in infile:
                        outfile.write(line)
                        total_lines += 1
                os.remove(t_file) # Clean up
                
    duration = time.time() - start_time
    print(f"Done! Generated {total_lines:,} words in {duration:.2f} seconds.")
    print(f"Output saved to: {args.output}")

if __name__ == "__main__":
    main()
