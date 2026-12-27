from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from .models import ComicBook, ComicRole, Person, Role, UserComic


class WriterGroupingTests(TestCase):
    def setUp(self):
        self.reader = CustomUser.objects.create_user(username='reader')
        self.client.force_login(self.reader)
        self.url = reverse('user_comics')

    def follow(self, title):
        comic = ComicBook.objects.create(comic_id=title, title=title, series=title, number='1', series_year='2026')
        UserComic.objects.create(user=self.reader, comic=comic)
        return comic

    def test_groups_preserve_sort_and_include_coauthors_and_uncredited_issues(self):
        first = self.follow('First')
        last = self.follow('Last')
        other = self.follow('Uncredited')
        writer = Role.objects.create(name='Writer')
        alex = Person.objects.create(name='Alex')
        sam = Person.objects.create(name='Sam')
        for comic, person in [(first, alex), (first, sam), (last, alex)]:
            ComicRole.objects.create(comic=comic, person=person, role=writer)
        ComicRole.objects.create(comic=other, person=sam, role=Role.objects.create(name='Artist'))

        response = self.client.get(self.url, {'group_by': 'writer', 'sort': '-comic__title'}, secure=True)

        self.assertContains(response, 'Alex')
        self.assertContains(response, 'Sam')
        self.assertContains(response, 'Unknown Writer')
        self.assertContains(response, 'name="comic_title"', count=1)
        groups = [(name, [item.comic.title for item in issues]) for name, issues in response.context['writer_groups']]
        self.assertEqual(groups, [('Alex', ['Last', 'First']), ('Sam', ['First']), ('Unknown Writer', ['Uncredited'])])

    def test_grouping_is_optional_and_keeps_empty_lists_private(self):
        self.follow('Private')
        response = self.client.get(self.url, secure=True)
        self.assertNotContains(response, 'Unknown Writer')
        self.assertContains(response, 'Private')

        self.client.force_login(CustomUser.objects.create_user(username='another'))
        response = self.client.get(self.url, {'group_by': 'writer'}, secure=True)
        self.assertNotContains(response, 'Private')
        self.assertContains(response, 'No followed comics')
        self.assertContains(response, 'name="comic_title"', count=1)
