"""
Printify Supplier Detection
Lightweight detector that scans HTML source for Printify indicators
"""

import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def detect_printify(html_content: str) -> bool:
    """
    Detect if a product page is sourced from Printify.
    
    Scans raw HTML for the text "printify" anywhere in the source (case-insensitive).
    
    Args:
        html_content: Raw HTML source code
        
    Returns:
        True if Printify is detected, False otherwise
    """
    if not html_content or len(html_content) < 20:
        return False
    
    # Convert to lowercase for case-insensitive search
    html_lower = html_content.lower()
    
    # Look for "printify" text anywhere
    if "printify" in html_lower:
        logger.info("✅ Printify detected: 'printify' found in HTML")
        return True
    
    return False


if __name__ == "__main__":
    """Test Printify detector"""
    
    print("=" * 80)
    print("Printify Detector Test")
    print("=" * 80)
    print()
    
    # Test case 1: Printify text found (lowercase)
    test_html_1 = """
    <html>
        <head><title>Product Page</title></head>
        <body>
            <div>Powered by printify</div>
        </body>
    </html>
    """
    result_1 = detect_printify(test_html_1)
    print(f"Test 1 (printify lowercase): {result_1} {'✅' if result_1 else '❌'}")
    print()
    
    # Test case 2: Printify text found (uppercase)
    test_html_2 = """
    <html>
        <script>
            var supplier = "PRINTIFY";
        </script>
    </html>
    """
    result_2 = detect_printify(test_html_2)
    print(f"Test 2 (PRINTIFY uppercase): {result_2} {'✅' if result_2 else '❌'}")
    print()
    
    # Test case 3: No Printify indicators
    test_html_3 = """
    <html>
        <head><title>Product Page</title></head>
        <body>
            <div class="product">
                <h1>Regular Product</h1>
                <p>SKU: ABC123456</p>
            </div>
        </body>
    </html>
    """
    result_3 = detect_printify(test_html_3)
    print(f"Test 3 (No Printify): {result_3} {'✅' if not result_3 else '❌'}")
    print()
    
    # Test case 4: Printify in URL
    test_html_4 = """
    <html>
        <body>
            <a href="https://www.printify.com/product/123">View on Printify</a>
        </body>
    </html>
    """
    result_4 = detect_printify(test_html_4)
    print(f"Test 4 (Printify in URL): {result_4} {'✅' if result_4 else '❌'}")
    print()
    
    # Test case 5: Mixed case
    test_html_5 = """
    <html>
        <footer>Supplier: PrInTiFy.com</footer>
    </html>
    """
    result_5 = detect_printify(test_html_5)
    print(f"Test 5 (Mixed case): {result_5} {'✅' if result_5 else '❌'}")
