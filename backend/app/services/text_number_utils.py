"""Utilities for converting between text and numeric representations."""

import re
from typing import Optional, List

# Word to number mapping for basic numbers
WORD_TO_NUM = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
    "million": 1000000, "billion": 1000000000,
    # Common variations
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
}

# Number to word mapping for digits 0-9 (for normalization)
NUM_TO_WORD = {str(i): word for word, i in WORD_TO_NUM.items() if i < 10 and word not in
               ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"]}
NUM_TO_WORD = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
               "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}


def text_to_number(text: str) -> Optional[int]:
    """
    Convert a text representation of a number to an integer.

    Examples:
        "twenty-five" -> 25
        "one hundred and twenty three" -> 123
        "forty two" -> 42
        "5" -> 5
        "fifteen" -> 15

    Args:
        text: The text to convert (e.g., "twenty-five", "one hundred")

    Returns:
        The integer value, or None if conversion fails
    """
    if not text:
        return None

    # Clean the input
    text = text.lower().strip()

    # If it's already a number, return it
    if text.isdigit():
        return int(text)

    # Handle decimal numbers (just take the integer part)
    if re.match(r'^\d+\.?\d*$', text):
        return int(float(text))

    # Replace hyphens and "and" with spaces
    text = text.replace("-", " ").replace(" and ", " ")

    # Split into words
    words = text.split()

    if not words:
        return None

    # Try to parse as compound number
    result = 0
    current = 0

    for word in words:
        word = word.strip()
        if not word:
            continue

        if word not in WORD_TO_NUM:
            # Unknown word - if we have a partial result, return it
            if result > 0 or current > 0:
                return result + current
            return None

        value = WORD_TO_NUM[word]

        if value == 100:
            # "hundred" multiplies the current value
            current = (current if current > 0 else 1) * 100
        elif value == 1000:
            # "thousand" multiplies current and adds to result
            current = (current if current > 0 else 1) * 1000
            result += current
            current = 0
        elif value >= 1000000:
            # "million", "billion" - multiply and add to result
            current = (current if current > 0 else 1) * value
            result += current
            current = 0
        else:
            current += value

    return result + current


def extract_number_from_text(text: str) -> Optional[str]:
    """
    Extract a number from text, handling both digit and word forms.

    Examples:
        "I am twenty-five years old" -> "25"
        "my age is 30" -> "30"
        "forty two" -> "42"

    Args:
        text: The text containing a number

    Returns:
        The number as a string, or None if no number found
    """
    if not text:
        return None

    text = text.lower().strip()

    # First, try to find digit numbers
    digit_match = re.search(r'\d+\.?\d*', text)
    if digit_match:
        num_str = digit_match.group()
        # Return as integer string if it's a whole number
        if '.' in num_str:
            return str(int(float(num_str)))
        return num_str

    # Try to find word numbers
    # Build a pattern for number words
    number_words = list(WORD_TO_NUM.keys())

    # Find sequences of number words
    words = text.replace("-", " ").split()
    number_sequence = []

    for word in words:
        word_clean = word.strip(".,!?;:'\"")
        if word_clean in WORD_TO_NUM:
            number_sequence.append(word_clean)
        elif number_sequence:
            # End of number sequence
            break

    if number_sequence:
        number_text = " ".join(number_sequence)
        result = text_to_number(number_text)
        if result is not None:
            return str(result)

    return None


def normalize_string_with_numbers(text: str) -> str:
    """
    Normalize a string by converting all number words to digits.

    Examples:
        "Choice two" -> "Choice 2"
        "Option three" -> "Option 3"
        "twenty-five dollars" -> "25 dollars"

    Args:
        text: The text to normalize

    Returns:
        The normalized text with numbers as digits
    """
    if not text:
        return text

    result = text

    # First handle compound numbers like "twenty-five", "thirty-two"
    compound_pattern = r'\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[-\s]?(one|two|three|four|five|six|seven|eight|nine)\b'

    def replace_compound(match):
        tens = match.group(1).lower()
        ones = match.group(2).lower()
        tens_val = WORD_TO_NUM.get(tens, 0)
        ones_val = WORD_TO_NUM.get(ones, 0)
        return str(tens_val + ones_val)

    result = re.sub(compound_pattern, replace_compound, result, flags=re.IGNORECASE)

    # Then handle single number words
    for word, num in WORD_TO_NUM.items():
        if num <= 100:  # Only replace basic numbers
            # Use word boundaries to avoid partial matches
            pattern = r'\b' + word + r'\b'
            result = re.sub(pattern, str(num), result, flags=re.IGNORECASE)

    return result


def normalize_for_comparison(text: str) -> str:
    """
    Normalize text for comparison by converting numbers and lowercasing.

    This is useful for comparing dropdown options where "Choice 2" should
    match "Choice two".

    Args:
        text: The text to normalize

    Returns:
        Normalized lowercase text with numbers as digits
    """
    if not text:
        return ""

    normalized = normalize_string_with_numbers(text)
    # Remove extra whitespace and lowercase
    normalized = " ".join(normalized.lower().split())
    return normalized


def fuzzy_match_option(user_input: str, options: List[str]) -> Optional[str]:
    """
    Find the best matching option from a list, handling number variations.

    Examples:
        fuzzy_match_option("Choice two", ["Choice 1", "Choice 2"]) -> "Choice 2"
        fuzzy_match_option("option 3", ["Option 1", "Option 2", "Option 3"]) -> "Option 3"

    Args:
        user_input: The user's input
        options: List of valid options

    Returns:
        The matching option, or None if no match found
    """
    if not user_input or not options:
        return None

    user_normalized = normalize_for_comparison(user_input)

    # First try exact match after normalization
    for opt in options:
        opt_normalized = normalize_for_comparison(opt)
        if user_normalized == opt_normalized:
            return opt

    # Try partial match (user input contained in option or vice versa)
    for opt in options:
        opt_normalized = normalize_for_comparison(opt)
        if user_normalized in opt_normalized or opt_normalized in user_normalized:
            return opt

    # Try matching just the number part
    user_number = extract_number_from_text(user_input)
    if user_number:
        for opt in options:
            opt_number = extract_number_from_text(opt)
            if opt_number and user_number == opt_number:
                return opt

    return None
