"""
This is needed for beget.com shared web hosting, do not edit.
"""
import os
import sys

site_user_root_dir = '/home/y/yktaer51/easycite.jfkerman.me/public_html'
sys.path.insert(0, site_user_root_dir + '/easycite')
sys.path.insert(1, site_user_root_dir + '/easycite/easycite')
sys.path.insert(3, site_user_root_dir + '/venv/lib/python3.10/site-packages')

from easycite import create_app

application = create_app()
