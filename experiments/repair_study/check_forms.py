"""Re-use the established offline browser test with synthetic forms only."""
from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess
from .shared import RUN,PRIOR_CODE,need,read
from . import review


def fixture(n):
    return {str(i):dict(text='示例题</script><img src=x>',
            sources=[f'🍋材料第{i}条，测试文字。']+['第二段示例。']*(1 if n==0 else 3)) for i in range(12)}


def check():
    path=RUN/'tmp'
    path.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(prefix='fixture_forms_',dir=path) as directory:
        folder=Path(directory).resolve()
        need(folder.parent==path.resolve() and folder.name.startswith('fixture_forms_'),'Unexpected path')
        expected={}
        for slot in range(2):
            for role in review.ROLES:
                form,_=review.questionnaire(fixture(slot),role,slot)
                name=form['role']
                expected[name]=form
                (folder/(name+'.html')).write_bytes(review.page(form))
        src=(PRIOR_CODE/'review.test.cjs').read_text('utf8')
        target="['A','B']"
        need(src.count(target)==1,'Browser test changed')
        test=folder/'synthetic.cjs'
        test.write_text(src.replace(target,repr(list(expected))),encoding='utf8')
        subprocess.run(['node',str(test),str(folder)],check=True,timeout=150)
        for name,form in expected.items():
            result=read(folder/(name+'导出核读结果.json'))
            entries=review.validate(form,result)
            need(len(entries)==12 and result['answers'][0]['quote']['start']==1,'Unicode offset')
            try:
                test=next(v for k,v in expected.items() if k!=name)
                review.validate(test,result)
            except ValueError:
                continue
            raise ValueError('Wrong form accepted')
    print('Verified four synthetic exports and round isolation')


if __name__=='__main__':
    check()
