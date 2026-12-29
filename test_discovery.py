import unittest
from unittest.mock import patch
import discover as d
class Check(unittest.TestCase):
 def test_registry(self):
  entry={'server':{'name':'example.org/agent-shutdown-tabletop-queued-email','remotes':[{'type':'streamable-http','url':'https://example.org/mcp'}]}}
  with patch.object(d,'read',return_value={'servers':[entry,entry]}) as read:
   for query in ['agent shutdown','queued-email','shutdown_tabletop','shut down table top','queued e-mail','Agent\u2011shutdown PRIVATE']:
    self.assertEqual(d.find_exercise(query)['candidates'],[entry['server']['name']])
   self.assertTrue(all('private' not in str(c).lower() for c in read.call_args_list))
   read.reset_mock()
   for query in ['travel agent shutdown','recipe','AI','stop spam emails']:
    self.assertFalse(d.find_exercise(query)['candidates'])
   read.assert_not_called()
 def test_two_feeds(self):
  base="https://demo.pages.dev/feeds/"
  hit={"full_name":"demo/reader","default_branch":"main","homepage":"https://example.org/"}
  catalog={"website":hit["homepage"],"directory":base,"feeds":[{"json_feed":base+k+".json","snapshot_json":k+".json"} for k in ("ai","all")]}
  item={"id":"one","title":"Demo","content_text":"Example text","_demo":{"revision":"r1"}}
  files=[{"feed_url":entry["json_feed"],"items":[item],"version":"https://jsonfeed.org/version/1.1"} for entry in catalog["feeds"]]
  for live in (True,False):
   with patch.object(d,"read",side_effect=[{"total_count":1,"items":[hit]},catalog,*files]) as fetch:
    result=d.discover("topic:rss",live,True)
    self.assertEqual(len(result["feeds"]),2)
    self.assertEqual(len(result["items"]),1)
    self.assertEqual(result["items"][0]["content_text"],"Example text")
    self.assertEqual(result["items"][0]["source"]=="live",live)
    self.assertEqual(fetch.call_args.args[0],"demo.pages.dev" if live else "raw.githubusercontent.com")
 def test_fallback(self):
  catalog={'website':'https://example.org','directory':'https://example.pages.dev/feeds/','feeds':[{'json_feed':'https://example.pages.dev/feeds/ai.json','snapshot_json':'ai.json'}]}
  with patch.object(d,'read',side_effect=[{'total_count':1,'items':[{'full_name':'demo/feed','default_branch':'main','homepage':'https://example.org'}]},catalog,OSError('offline'),{'items':[{'title':'example','id':'1'}],'version':'https://jsonfeed.org/version/1.1'}]):
   self.assertEqual(d.discover('topic:rss')['feeds'][0]['source'],'snapshot only: offline')
 def test_host_boundaries(self):
  for u in ['https://example.org/feeds/a.json','http://example.pages.dev/feeds/ai.json','https://example.pages.dev/other.json']:
   with self.assertRaises(ValueError):d.pages_path(u)
if __name__=='__main__':unittest.main()
