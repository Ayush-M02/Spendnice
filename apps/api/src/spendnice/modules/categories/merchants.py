"""Merchants most people in India pay, with the category each one suggests.

Manual entry suggests them as people type; the statement categoriser (M5) will match them too.
"""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class Merchant:
    name: str
    category_id: str


_BY_CATEGORY: Final = {
    "food": (
        "Zomato", "Swiggy", "Third Wave Coffee", "Domino's Pizza", "Chai Point",
        "Meghana Foods", "Rameshwaram Cafe", "McDonald's", "Starbucks", "KFC",
    ),
    "groc": ("BigBasket", "Reliance Smart", "Blinkit", "DMart", "Zepto", "Swiggy Instamart"),
    "shop": ("Amazon", "Flipkart", "Myntra", "Decathlon", "Croma", "Ajio", "Nykaa", "Meesho"),
    "trans": ("Uber", "Ola", "Rapido", "Namma Metro", "Indian Oil", "IRCTC", "redBus"),
    "util": ("BESCOM", "Airtel", "Jio", "ACT Fibernet", "BWSSB", "Indane", "Tata Power"),
    "ent": ("Netflix", "BookMyShow", "Spotify", "PVR INOX", "JioHotstar", "Prime Video"),
    "health": ("Apollo Pharmacy", "Tata 1mg", "Practo", "PharmEasy", "Cult.fit"),
    "edu": ("Coursera", "Udemy", "Sapna Book House", "Unacademy"),
}  # fmt: skip

KNOWN_MERCHANTS: Final = tuple(
    Merchant(name, category_id) for category_id, names in _BY_CATEGORY.items() for name in names
)
