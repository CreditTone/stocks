from setuptools import find_packages, setup

setup(
    name='stocks-crawler',
    version='2.2.0',
    description='Standalone Scrapy project for Atlas macro and market data',
    python_requires='>=3.6',
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        'Scrapy>=2.5,<2.10; python_version < \"3.8\"',
        'Scrapy>=2.11,<3; python_version >= \"3.8\"',
        'PyMySQL>=0.10,<1.1; python_version < \"3.8\"',
        'PyMySQL>=1.1; python_version >= \"3.8\"',
        'openpyxl>=3.0,<3.1; python_version < \"3.8\"',
        'openpyxl>=3.1,<4; python_version >= \"3.8\"',
        'xlrd>=2.0,<3',
    ],
    entry_points={'scrapy': ['settings = stocks_crawler.settings']},
)
