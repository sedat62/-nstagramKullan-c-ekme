import unittest
from app import extract_username

class TestUrlParser(unittest.TestCase):
    def test_clean_username(self):
        self.assertEqual(extract_username("instagram"), "instagram")
        self.assertEqual(extract_username("  instagram  "), "instagram")
        
    def test_at_username(self):
        self.assertEqual(extract_username("@instagram"), "instagram")
        
    def test_full_url(self):
        self.assertEqual(extract_username("https://www.instagram.com/instagram/"), "instagram")
        self.assertEqual(extract_username("https://instagram.com/instagram"), "instagram")
        
    def test_url_with_query_params(self):
        self.assertEqual(
            extract_username("https://www.instagram.com/instagram?igsh=MXRkYW50aWd1&utm_source=qr"), 
            "instagram"
        )
        
    def test_url_with_trailing_slash_and_params(self):
        self.assertEqual(
            extract_username("https://www.instagram.com/instagram/?igsh=123"), 
            "instagram"
        )

if __name__ == "__main__":
    unittest.main()
