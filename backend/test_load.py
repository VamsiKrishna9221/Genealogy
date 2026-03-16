"""Load testing script for 50+ concurrent users."""
import concurrent.futures
import time
import requests
from typing import List, Dict
import statistics
from datetime import datetime


class LoadTester:
    """Load testing for Manufacturing Genealogy API."""

    def __init__(self, base_url: str = "http://localhost:3002", num_workers: int = 50):
        """Initialize load tester.
        
        Args:
            base_url: Base URL of the API
            num_workers: Number of concurrent workers
        """
        self.base_url = base_url
        self.num_workers = num_workers
        self.results: List[Dict] = []

    def test_products_endpoint(self) -> Dict:
        """Test products endpoint."""
        try:
            start = time.time()
            response = requests.get(f"{self.base_url}/api/products", timeout=10)
            duration = time.time() - start
            
            return {
                "endpoint": "/api/products",
                "status_code": response.status_code,
                "duration": duration,
                "success": response.status_code == 200,
                "error": None
            }
        except Exception as e:
            return {
                "endpoint": "/api/products",
                "status_code": 0,
                "duration": 0,
                "success": False,
                "error": str(e)
            }

    def test_batches_endpoint(self, product_code: str = "504001") -> Dict:
        """Test batches endpoint."""
        try:
            start = time.time()
            response = requests.get(
                f"{self.base_url}/api/batches?product_code={product_code}",
                timeout=10
            )
            duration = time.time() - start
            
            return {
                "endpoint": f"/api/batches?product_code={product_code}",
                "status_code": response.status_code,
                "duration": duration,
                "success": response.status_code == 200,
                "error": None
            }
        except Exception as e:
            return {
                "endpoint": f"/api/batches?product_code={product_code}",
                "status_code": 0,
                "duration": 0,
                "success": False,
                "error": str(e)
            }

    def test_genealogy_endpoint(self, batch_no: str = "P9A23008") -> Dict:
        """Test genealogy endpoint."""
        try:
            start = time.time()
            response = requests.get(
                f"{self.base_url}/api/genealogy?batch_no={batch_no}",
                timeout=30
            )
            duration = time.time() - start
            
            return {
                "endpoint": f"/api/genealogy?batch_no={batch_no}",
                "status_code": response.status_code,
                "duration": duration,
                "success": response.status_code == 200,
                "error": None
            }
        except Exception as e:
            return {
                "endpoint": f"/api/genealogy?batch_no={batch_no}",
                "status_code": 0,
                "duration": 0,
                "success": False,
                "error": str(e)
            }

    def test_manufacturers_endpoint(self) -> Dict:
        """Test manufacturers endpoint."""
        try:
            start = time.time()
            response = requests.get(
                f"{self.base_url}/api/manufacturers",
                timeout=10
            )
            duration = time.time() - start
            
            return {
                "endpoint": "/api/manufacturers",
                "status_code": response.status_code,
                "duration": duration,
                "success": response.status_code == 200,
                "error": None
            }
        except Exception as e:
            return {
                "endpoint": "/api/manufacturers",
                "status_code": 0,
                "duration": 0,
                "success": False,
                "error": str(e)
            }

    def run_concurrent_test(self, test_func, num_requests: int = None) -> List[Dict]:
        """Run concurrent requests.
        
        Args:
            test_func: Function to test
            num_requests: Number of concurrent requests (default: num_workers)
        
        Returns:
            List of test results
        """
        if num_requests is None:
            num_requests = self.num_workers
        
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            futures = [
                executor.submit(test_func)   #Each call to submit() returns a Future object.-a task that will complete later
                for _ in range(num_requests)  
            ]
            
            for future in concurrent.futures.as_completed(futures):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    results.append({
                        "status_code": 0,
                        "success": False,
                        "error": str(e),
                        "duration": 0
                    })
        
        return results

    def print_results_summary(self, results: List[Dict], test_name: str):
        """Print summary of test results.
        
        Args:
            results: List of test results
            test_name: Name of the test
        """
        print(f"\n{'='*80}")
        print(f"Load Test: {test_name}")
        print(f"{'='*80}")
        print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Total Requests: {len(results)}")
        
        successful = sum(1 for r in results if r.get("success"))
        failed = len(results) - successful
        
        print(f"Successful: {successful} ({successful/len(results)*100:.1f}%)")
        print(f"Failed: {failed} ({failed/len(results)*100:.1f}%)")
        
        durations = [r.get("duration", 0) for r in results if r.get("success")]
        if durations:
            print(f"\nResponse Time Statistics (seconds):")
            print(f"  Min: {min(durations):.3f}s")
            print(f"  Max: {max(durations):.3f}s")
            print(f"  Mean: {statistics.mean(durations):.3f}s")
            print(f"  Median: {statistics.median(durations):.3f}s")
            if len(durations) > 1:
                print(f"  Std Dev: {statistics.stdev(durations):.3f}s")
        
        # Print status code distribution
        status_codes = {}
        for r in results:
            code = r.get("status_code")
            status_codes[code] = status_codes.get(code, 0) + 1
        
        print(f"\nStatus Code Distribution:")
        for code in sorted(status_codes.keys()):
            count = status_codes[code]
            print(f"  {code}: {count} ({count/len(results)*100:.1f}%)")
        
        # Print errors if any
        errors = [r.get("error") for r in results if r.get("error")]
        if errors:
            print(f"\nErrors ({len(errors)}):")
            unique_errors = {}
            for error in errors:
                unique_errors[error] = unique_errors.get(error, 0) + 1
            
            for error, count in unique_errors.items():
                print(f"  {error}: {count} occurrences")

    def run_all_tests(self, num_concurrent_users: int = 50):
        """Run all load tests with specified number of concurrent users.
        
        Args:
            num_concurrent_users: Number of concurrent users to simulate
        """
        print(f"\n{'#'*80}")
        print(f"# Manufacturing Genealogy API Load Test")
        print(f"# Starting: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"# Concurrent Users: {num_concurrent_users}")
        print(f"{'#'*80}")
        
        # Test 1: Products Endpoint
        print("\n[1/4] Testing Products Endpoint...")
        products_results = self.run_concurrent_test(
            self.test_products_endpoint,
            num_concurrent_users
        )
        self.print_results_summary(products_results, "Products Endpoint")
        
        # Test 2: Manufacturers Endpoint
        print("\n[2/4] Testing Manufacturers Endpoint...")
        manufacturers_results = self.run_concurrent_test(
            self.test_manufacturers_endpoint,
            num_concurrent_users
        )
        self.print_results_summary(manufacturers_results, "Manufacturers Endpoint")
        
        # Test 3: Batches Endpoint
        print("\n[3/4] Testing Batches Endpoint...")
        batches_results = self.run_concurrent_test(
            lambda: self.test_batches_endpoint("504001"),
            num_concurrent_users
        )
        self.print_results_summary(batches_results, "Batches Endpoint")
        
        # Test 4: Genealogy Endpoint (heavier operation)
        print("\n[4/4] Testing Genealogy Endpoint...")
        genealogy_results = self.run_concurrent_test(
            lambda: self.test_genealogy_endpoint("P9A23008"),
            num_concurrent_users
        )
        self.print_results_summary(genealogy_results, "Genealogy Endpoint")
        
        # Overall Summary
        self._print_overall_summary(
            products_results,
            manufacturers_results,
            batches_results,
            genealogy_results
        )

    def _print_overall_summary(self, *test_results):
        """Print overall summary of all tests."""
        print(f"\n{'='*80}")
        print(f"OVERALL SUMMARY")
        print(f"{'='*80}")
        
        all_results = []
        for results in test_results:
            all_results.extend(results)
        
        total_requests = len(all_results)
        successful_requests = sum(1 for r in all_results if r.get("success"))
        failed_requests = total_requests - successful_requests
        
        print(f"Total Requests: {total_requests}")
        print(f"Total Successful: {successful_requests} ({successful_requests/total_requests*100:.1f}%)")
        print(f"Total Failed: {failed_requests} ({failed_requests/total_requests*100:.1f}%)")
        
        durations = [r.get("duration", 0) for r in all_results if r.get("success")]
        if durations:
            print(f"\nOverall Response Time Statistics:")
            print(f"  Min: {min(durations):.3f}s")
            print(f"  Max: {max(durations):.3f}s")
            print(f"  Mean: {statistics.mean(durations):.3f}s")
            print(f"  Median: {statistics.median(durations):.3f}s")
        
        print(f"\nTest Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*80}\n")


def main():
    """Run load tests."""
    import sys
    
    base_url = "http://localhost:3002"
    
    # Check if custom number of users provided
    num_users = 50  # Default
    if len(sys.argv) > 1:
        try:
            num_users = int(sys.argv[1])
        except ValueError:
            print(f"Invalid number of users: {sys.argv[1]}")
            print("Usage: python test_load.py [num_users]")
            sys.exit(1)
    
    tester = LoadTester(base_url=base_url, num_workers=num_users)
    
    try:
        tester.run_all_tests(num_users)
    except KeyboardInterrupt:
        print("\n\nLoad test interrupted by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\nError during load test: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
