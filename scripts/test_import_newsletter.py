from datetime import date, datetime
import unittest
from unittest.mock import patch
import import_newsletter as importer
import xml.etree.ElementTree as ET

from import_newsletter import Article, TAXONOMY, already_imported, identity, make_svg, tags_for, third_friday

ISSUE = "https://newsletter.themoderncompass.io/p/finding-direction-from-an-unlikely-place"


class NewsletterTest(unittest.TestCase):
    def test_third_friday_each_month(self):
        for year in range(2026, 2031):
            for month in range(1, 13):
                self.assertEqual(sum(third_friday(date(year, month, day)) for day in range(1, 29)), 1)
        self.assertTrue(third_friday(date(2026, 12, 18)))
        self.assertFalse(third_friday(date(2026, 12, 19)))

        self.assertTrue(third_friday(date(2027, 5, 21)))
        self.assertFalse(third_friday(date(2027, 5, 15)))

    def test_scheduled_import_selects_same_central_day(self):
        def entry(slug, pub_date):
            return ET.fromstring(f"<item><title>{slug}</title><link>https://newsletter.themoderncompass.io/p/{slug}</link><pubDate>{pub_date}</pubDate></item>")
        entries = [entry("previous-day", "Fri, 21 May 2027 04:30:00 +0000"),
                   entry("friday-issue", "Fri, 21 May 2027 11:00:00 +0000"),
                   entry("future-issue", "Fri, 21 May 2027 12:00:00 +0000")]
        now = datetime(2027, 5, 21, 6, 10, tzinfo=importer.CENTRAL)
        with patch("sys.argv", ["import_newsletter.py", "--scheduled"]), \
             patch.object(importer, "datetime") as clock, \
             patch.object(importer, "read_feed", return_value=entries) as fetch, \
             patch.object(importer, "already_imported", return_value=True) as existing:
            clock.now.return_value = now
            importer.main()
            fetch.assert_called_once_with(None)
            existing.assert_called_once_with("friday-issue", "https://newsletter.themoderncompass.io/p/friday-issue", "friday-issue")

    def test_duplicate_with_different_filename(self):
        url, slug = identity("https://newsletter.themoderncompass.io/p/reclaim-your-time")
        self.assertTrue(already_imported(slug, url, "An unrelated alias"))
        url, slug = identity("https://newsletter.themoderncompass.io/p/vice-city-vices-bad-habits-and-breaking-both")
        self.assertTrue(already_imported(slug, url, "Vice City"))

    def test_content_and_platform_chrome(self):
        fixture = ("<div class='beehiiv'><style>platform style</style><div class='beehiiv__body'>"
                   "<p>Hello {{ name | there }},</p><h2 id='heading'>A heading</h2>"
                   "<ol start='3'><li><b>Original</b> &amp; <i>emphasis</i></li></ol>"
                   "<p>" + "Original words. " * 70 + "</p>"
                   "<img alt='Caption' src='https://media.beehiiv.com/photo.png' onerror='untrusted()'>"
                   "<a href='https://example.org/example?x=1&amp;y=2'>Original link</a>"
                   "</div><div class='beehiiv__footer'>Powered by beehiiv</div></div>")
        article = Article(ISSUE)
        body = article.parse(fixture)
        self.assertIn("<p>Hello there,</p>", body)
        self.assertIn('<ol start="3"><li><b>Original</b> &amp; <i>emphasis</i></li></ol>', body)
        self.assertEqual(article.images, ["https://media.beehiiv.com/photo.png"])
        self.assertEqual(article.links, ["https://example.org/example?x=1&y=2"])
        for excluded in ("onerror", "Powered by beehiiv", "platform style"):
            self.assertNotIn(excluded, body)

    def test_unsupported_material_needs_review(self):
        for fragment in ("<iframe></iframe>",
                         '<a href="https://example.org/file?X-Amz-Signature=abc">PDF</a>',
                         '<a href="javascript:void(0)">unsafe link</a>'):
            with self.subTest(fragment=fragment), self.assertRaises(ValueError):
                Article(ISSUE).parse(f'<div class="beehiiv__body">{fragment}</div>')

    def test_thumbnail_and_existing_categories(self):
        title = "Finding Direction From an Unlikely Place"
        tags = tags_for(title, "direction learn grow strengths")
        self.assertEqual(tags, ["Growth"])
        self.assertEqual(tags_for("Navigating a Career Transition", "career transition"), ["Life Transition", "Career"])
        self.assertLessEqual(len(tags), 2)
        self.assertTrue(set(tags) <= TAXONOMY.keys())
        art = ET.fromstring(make_svg(title, tags))
        self.assertEqual((art.get("width"), art.get("height")), ("1200", "630"))
        self.assertFalse(art.findall(".//{http://www.w3.org/2000/svg}text"))
        self.assertEqual(art.find("{http://www.w3.org/2000/svg}rect").get("fill"), "#ffffff")
        self.assertNotEqual(make_svg(title, tags),
                            make_svg("Breaking a Bad Habit", ["Productivity"]))


if __name__ == "__main__":
    unittest.main()
