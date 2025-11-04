import bs4, json, aiohttp, asyncio

books = {}

async def fetch_book(bookId):
    bookId = str(bookId).rjust(8, "0")
    url = f"https://resources.pearsonactivelearn.com/r{bookId[:2]}/r{bookId[:4]}/r{bookId[:6]}/r{bookId[:8]}/current/OPS/book.ncx"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status == 200:
                soup = bs4.BeautifulSoup(await response.content.read(), "xml")
                title = soup.find("docTitle").find("text").text
                books[bookId] = title
        
async def main(start, end, buffer):
    tasks = []
    for bookId in range(start, end+1):
        tasks.append(fetch_book(bookId))
        if len(tasks) == buffer:
            print(f"Cleaning tasks: {int(bookId / buffer)}/{int(100000000 / buffer)}")
            print(books)
            await asyncio.gather(*tasks)
            tasks = []
    if tasks:
        await asyncio.gather(*tasks)

try:
    if __name__ == "__main__":
        asyncio.run(main(0, 99999999, 1000))
finally:
    with open("database.json", "w+") as f:
        f.write(json.dumps(books, indent=4))