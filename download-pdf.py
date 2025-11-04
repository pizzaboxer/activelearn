import libpdfbuilder
import requests
import sys

if __name__ == "__main__":
	if len(sys.argv) < 2:
		print(f"Usage: {sys.argv[0]} <book ids>")
	else:
		session = requests.Session()

		for bookId in sys.argv[1:]:
			bookId = bookId.rjust(8, "0")
			libpdfbuilder.downloadBook(bookId, session)