from jinja2 import Environment, FileSystemLoader
from datetime import datetime, timezone
from pathlib import Path

script_dir = Path(__file__).parent.resolve()

env = Environment(
    loader=FileSystemLoader(script_dir / 'templates'),
    autoescape=False
)

import utils.bot as bot
import utils.project as project
import utils.history as history

def process(article):
    try:
        template = env.get_template('generate.md')
        prompt = template.render(
            title=article['title'],
            url=article['url'],
            article=project.read(article['path']),
            headings=article['headings'],
            date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            dd_date=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z")
        )

        post_content = bot.get_post(prompt)
        return history.write({
            'article': article,
            'content': post_content
        })
    except Exception as e:
        print(f"Error processing article '{article.get('title', 'unknown')}': {e}")
        return None

if __name__ == '__main__':
    template = env.get_template('prompt.md')
    prompt = template.render(
        articles=project.get(),
        visited=history.get(),
        datetime=datetime.now(timezone.utc).strftime("%Y-%m-%d (%W %w) %H:%M:%S")
    )

    choices = bot.get_choice(prompt)
    result = [process(article) for article in choices]
    print(result)
