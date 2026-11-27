# -*- coding: utf-8 -*-
"""Scrapy settings for the standalone Atlas Stocks crawler project."""
from __future__ import unicode_literals

import sys

BOT_NAME = 'stocks_crawler'
SPIDER_MODULES = ['stocks_crawler.spiders']
NEWSPIDER_MODULE = 'stocks_crawler.spiders'

if sys.platform.startswith('linux'):
    TWISTED_REACTOR = 'twisted.internet.epollreactor.EPollReactor'
else:
    TWISTED_REACTOR = 'twisted.internet.selectreactor.SelectReactor'

ROBOTSTXT_OBEY = False
TELNETCONSOLE_ENABLED = False
LOG_LEVEL = 'INFO'

# Individual spiders provide their own throttling and MySQL settings because
# the upstream APIs have different limits.
ITEM_PIPELINES = {
    'stocks_crawler.pipelines.MysqlTwistedPipeline': 302,
}
