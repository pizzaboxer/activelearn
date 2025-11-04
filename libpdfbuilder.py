import bs4
import img2pdf
import io
import os
import pypdf

def makeDirs(path):
	if not os.path.exists(path):
		os.makedirs(path)

def recurseNavPoints(node):
	workingTree = []
	navPoints = node.find_all("navPoint", recursive=False)

	for navPoint in navPoints:
		navpointData = {
			"filename": navPoint.find("content")["src"],
			"title": navPoint.find("navLabel").find("text").text
		}

		if navPoint.find_all("navPoint", recursive=False):
			navpointData["children"] = recurseNavPoints(navPoint)

		workingTree.append(navpointData)

	return workingTree

def recurseOutlines(pages, writer, node, parentOutline=None):
	for chapter in node:
		# find index of chapter's page
		pageIndex = 0
		while pageIndex < len(pages) - 1:
			if pages[pageIndex]["filename"] == chapter["filename"]:
				break

			pageIndex += 1

		outline = writer.add_outline_item(chapter["title"], pageIndex + 1, parentOutline)

		if "children" in chapter:
			recurseOutlines(pages, writer, chapter["children"], outline)

def downloadBook(bookId, session):
	makeDirs("covers/")
	makeDirs("pages/")
	makeDirs("pdfs/")

	pages = []
	chapters = []
	pageFiles = []

	coverLocation = f"covers/{int(bookId)}.jpg"
	pagesFolder = f"pages/{bookId}"
	baseUrl = f"https://resources.pearsonactivelearn.com/r{bookId[:2]}/r{bookId[:4]}/r{bookId[:6]}/r{bookId[:8]}/current"

	ebookRequest = session.get(f"{baseUrl}/OPS/book.ncx")

	# parse table of contents page to build page/chapter list
	soup = bs4.BeautifulSoup(ebookRequest.content, "xml")
	title = soup.find("docTitle").find("text").text
	navMap = soup.find("navMap")
	pageTargets = soup.find("pageList").find_all("pageTarget")

	chapters = recurseNavPoints(navMap)

	print("")
	print(f"downloading \"{title}\" (ID {bookId})...")

	hasCover = True

	if not os.path.exists(coverLocation):
		hasCover = False

		imageReq = session.get(f"{baseUrl}/OPS/images/cover.jpg")

		if imageReq.status_code == 200:
			hasCover = True
			
			with open(coverLocation, "wb") as file:
				file.write(imageReq.content)

	if hasCover:
		pageFiles.append(coverLocation)

	# build page list, xhtml filename corresponds to the jpeg file
	for pageTarget in pageTargets:
		filename = pageTarget.find("content")["src"]

		if filename == "toc.xhtml":
			continue

		pageNum = pageTarget.find("navLabel").find("text").text

		if pageNum is None:
			pageNum = "i" # register as roman numeral
		else:
			pageNum = pageNum.replace("Page ", "")

		pages.append({
			"filename": filename,
			"image": filename.replace(".xhtml", ".jpg").replace(".html", ".pdf.jpg"),
			"number": pageNum,
			"actualNumber": int(pageTarget["value"])
		})

	pagesFolderExisted = True

	if not os.path.exists(pagesFolder):
		os.makedirs(pagesFolder)
		pagesFolderExisted = False

	count = 1
	totalCount = len(pages)

	for page in pages:
		imageFile = page['image']
		imageLocation = f"{pagesFolder}/{imageFile}"

		if not pagesFolderExisted:
			while True:
				print(
					f"downloading page {page['number']} [{count}/{totalCount}]...", 
					flush=True, end="")

				image = session.get(f"{baseUrl}/OPS/images/{imageFile}").content

				with open(imageLocation, "wb") as file:
					file.write(image)

				if os.path.exists(imageLocation):
					print(" done!")
					break

				print(" failed! (integrity check failed, retrying...)", flush=True)

		count += 1
		pageFiles.append(imageLocation)

	print("building pdf...", flush=True, end="")		

	# build initial pdf from just the images
	images = img2pdf.convert(pageFiles, rotation=img2pdf.Rotation.ifvalid)
		
	# use pypdf to alter the pdf to add labels and outlines
	reader = pypdf.PdfReader(io.BytesIO(images))
	writer = pypdf.PdfWriter()

	for page in reader.pages:
		writer.add_page(page)

	pageIndexOffset = 0

	# set labels
	if hasCover:
		# set the cover page as having no page number 
		# (no style, blank prefix)
		writer.set_page_label(
			page_index_from=0, 
			page_index_to=0, 
			style=None, 
			prefix=" ")
		pageIndexOffset = 1

	# get the last page that roman numerals are used on
	# we check for page number 0 because sometimes pearson is stupid
	# and accidentally marks the last preface page as page number 0
	lastRomanIndex = 0
	for page in pages:
		if page["number"].isdigit() and page["number"] != "0":
			break

		lastRomanIndex += 1

	if lastRomanIndex != 0:
		writer.set_page_label(
			page_index_from=pageIndexOffset, 
			page_index_to=lastRomanIndex - 1 + pageIndexOffset, 
			style="/r")

	if lastRomanIndex != len(pages):
		# set rest of the pages as regular arabic
		writer.set_page_label(
			page_index_from=lastRomanIndex + pageIndexOffset, 
			page_index_to=len(pages) - 1 + pageIndexOffset, 
			style="/D")

	# set outlines
	recurseOutlines(pages, writer, chapters)

	for char in "\\/:*?\"<>|":
		title = title.replace(char, "-")

	finalPdfLocation = f"pdfs/{int(bookId)} - {title}.pdf"

	with open(finalPdfLocation, "wb") as file:
		writer.write(file)

	print(" done!", flush=True)

	print("cleaning up temp downloads...", flush=True, end="")

	for file in pageFiles:
		if not file.startswith("covers/"):
			os.remove(file)

	os.rmdir(pagesFolder)

	print(" done!", flush=True)

	print(f"pdf has been saved to \"{finalPdfLocation}\" :D")