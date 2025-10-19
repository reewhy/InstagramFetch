import requests
import json
import time
from datetime import datetime
from typing import List, Dict, Optional


class InstagramScraper:
    def __init__(self, username: str):
        self.username = username
        self.base_url = "https://www.instagram.com"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'X-IG-App-ID': '936619743392459',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.instagram.com/',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def get_user_id(self) -> Optional[str]:
        """Get user ID from username"""
        try:
            url = f"{self.base_url}/api/v1/users/web_profile_info/?username={self.username}"
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            return data['data']['user']['id']
        except Exception as e:
            print(f"Error getting user ID: {e}")
            return None

    def fetch_all_posts(self, max_posts: Optional[int] = None, delay: float = 2.0) -> List[Dict]:
        """
        Fetch all posts with pagination using the feed endpoint

        Args:
            max_posts: Maximum number of posts to fetch (None for all)
            delay: Delay between requests in seconds to avoid rate limiting
        """
        all_posts = []
        user_id = self.get_user_id()

        if not user_id:
            print("Could not get user ID")
            return []

        max_id = None
        has_more = True

        try:
            while has_more:
                if max_posts and len(all_posts) >= max_posts:
                    break

                # Use the user feed endpoint with pagination
                url = f"{self.base_url}/api/v1/feed/user/{user_id}/"
                params = {}
                if max_id:
                    params['max_id'] = max_id

                response = self.session.get(url, params=params)

                if response.status_code == 404:
                    print("User feed not accessible via this endpoint. Trying alternative method...")
                    return self._fetch_posts_alternative()

                response.raise_for_status()
                data = response.json()

                # Check if there are items
                items = data.get('items', [])
                if not items:
                    break

                # Process posts
                for item in items:
                    post = self._parse_post_from_feed(item)
                    all_posts.append(post)

                    if max_posts and len(all_posts) >= max_posts:
                        break

                print(f"Fetched {len(all_posts)} posts total...")

                # Check pagination
                has_more = data.get('more_available', False)
                max_id = data.get('next_max_id')

                if not has_more or not max_id:
                    break

                time.sleep(delay)  # Rate limiting

            print(f"Completed! Total posts: {len(all_posts)}")
            return all_posts[:max_posts] if max_posts else all_posts

        except Exception as e:
            print(f"Error fetching posts: {e}")
            print("Falling back to alternative method...")
            return self._fetch_posts_alternative()

    def _fetch_posts_alternative(self) -> List[Dict]:
        """Alternative method using web_profile_info (limited to ~12 posts)"""
        try:
            url = f"{self.base_url}/api/v1/users/web_profile_info/?username={self.username}"
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()

            edges = data['data']['user']['edge_owner_to_timeline_media']['edges']
            posts = [self._parse_post(edge['node']) for edge in edges]

            print(f"⚠️  Warning: Only fetched {len(posts)} posts (API limitation)")
            print("💡 For more posts, you may need to use Instagram's official Graph API")

            return posts
        except Exception as e:
            print(f"Error in alternative method: {e}")
            return []

    def _parse_post_from_feed(self, item: Dict) -> Dict:
        """Parse a post from the feed API"""
        try:
            return {
                'id': item.get('id', ''),
                'shortcode': item.get('code', ''),
                'caption': item.get('caption', {}).get('text', '') if item.get('caption') else '',
                'media_url': item.get('image_versions2', {}).get('candidates', [{}])[0].get('url', ''),
                'thumbnail_url': item.get('image_versions2', {}).get('candidates', [-1])[0].get('url', ''),
                'timestamp': datetime.fromtimestamp(item.get('taken_at', 0)).isoformat(),
                'likes': item.get('like_count', 0),
                'comments': item.get('comment_count', 0),
                'is_video': item.get('media_type') == 2,
                'permalink': f"https://www.instagram.com/p/{item.get('code', '')}/"
            }
        except Exception as e:
            print(f"Error parsing post: {e}")
            return {}

    def _parse_post(self, node: Dict) -> Dict:
        """Parse a post node from web_profile_info"""
        return {
            'id': node['id'],
            'shortcode': node['shortcode'],
            'caption': node.get('edge_media_to_caption', {}).get('edges', [{}])[0].get('node', {}).get('text', ''),
            'media_url': node.get('display_url', ''),
            'thumbnail_url': node.get('thumbnail_src', ''),
            'timestamp': datetime.fromtimestamp(node['taken_at_timestamp']).isoformat(),
            'likes': node.get('edge_liked_by', {}).get('count', 0),
            'comments': node.get('edge_media_to_comment', {}).get('count', 0),
            'is_video': node.get('is_video', False),
            'permalink': f"https://www.instagram.com/p/{node['shortcode']}/"
        }

    def get_user_info(self) -> Optional[Dict]:
        """Get user profile information"""
        try:
            url = f"{self.base_url}/api/v1/users/web_profile_info/?username={self.username}"
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            user = data['data']['user']

            return {
                'username': user['username'],
                'full_name': user['full_name'],
                'biography': user['biography'],
                'follower_count': user['edge_followed_by']['count'],
                'following_count': user['edge_follow']['count'],
                'post_count': user['edge_owner_to_timeline_media']['count'],
                'profile_pic_url': user.get('profile_pic_url_hd') or user.get('profile_pic_url'),
                'is_private': user.get('is_private', False),
                'is_verified': user.get('is_verified', False)
            }
        except Exception as e:
            print(f"Error fetching user info: {e}")
            return None

    def save_to_json(self, filename: str, max_posts: Optional[int] = None):
        """Fetch posts and user info, then save to JSON file"""
        print(f"Fetching data for @{self.username}...")

        user_info = self.get_user_info()

        if user_info and user_info.get('is_private'):
            print(f"\n⚠️  Warning: @{self.username} is a private account. You may not be able to fetch all posts.")

        posts = self.fetch_all_posts(max_posts=max_posts)

        data = {
            'user_info': user_info,
            'posts': posts,
            'total_posts_fetched': len(posts),
            'fetched_at': datetime.now().isoformat()
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        print(f"\n✅ Data saved to {filename}")
        if user_info:
            print(f"📊 User: @{user_info['username']}")
            print(f"📝 Total posts on profile: {user_info['post_count']}")
            print(f"💾 Posts fetched: {len(posts)}")


# Example usage
if __name__ == "__main__":
    # Replace with the Instagram username you want to scrape
    username = "si__card"

    scraper = InstagramScraper(username)

    # Save posts to JSON file
    # Set max_posts=None to attempt to fetch ALL posts
    # Set max_posts=50 to fetch only 50 posts, etc.
    scraper.save_to_json(f"{username}_posts.json", max_posts=None)

    print("\n" + "=" * 50)
    print("📌 Note: Instagram heavily restricts scraping.")
    print("   For reliable access to all posts, use the official")
    print("   Instagram Graph API: https://developers.facebook.com/docs/instagram-api")
    print("=" * 50)