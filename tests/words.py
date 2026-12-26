# What the administrator's page says about a node names the node: there is no server there. No panel needed: python tests/words.py
import pathlib, re, sys

root = pathlib.Path(__file__).resolve().parent.parent
wrong = [f'{l}: no missing_node with :node' for l in ('ar', 'de', 'en', 'es', 'fr', 'ru', 'zh-Hans')
         if not re.search(r"'missing_node' => '.*:node", (root / 'resources/lang' / l / 'trouble.php').read_text('utf-8'))]
if "'missing' ? 'missing_node'" not in (root / 'php/AdminController.php').read_text('utf-8'):
    wrong.append("AdminController: the nodes are not told apart from a server's node")
print('\n'.join(wrong) or 'words: in order')
sys.exit(1 if wrong else 0)
