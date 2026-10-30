"""Verify immutable runtime73 and explicit administrative sidecars before import.

The executable itself must first be hash-checked by the trusted root launcher.
Check and attestation are read only. A separately explicit private endpoint
delegates only to the verified bounded protocol and never prints its secret data.
"""
import argparse
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
import socket
import stat
import sys
import uuid

CANDIDATE='73d0c5351480875b44b8f9ebbb908c8da29a9cdd'
ARCHIVE='20626828d150db24bde104b5d769364cc7d574369393e5fa8521402cc1b681ef'
TOOLS_PARENT=Path('/opt/bmes-argus-window-tools')
ROOTS={'argus':Path('/opt/bmes-argus-observation/candidates')/CANDIDATE,
       'watchtower':Path('/opt/bmes-argus-administration/runtime')/CANDIDATE}
INSTALL_NAMES={'argus':'INSTALL-MANIFEST.json','watchtower':'ADMIN-RUNTIME-INSTALLATION.json'}
ACCOUNTS={'argus':('bmesecurity-SER','bmesecurity',1000,'/home/bmesecurity'),
          'watchtower':('vps-vii-watchtower','ddk-watchtower',999,'/opt/ddk-watchtower')}
LOADER='recovery/deploy/argus_bootstrap_loader.py'
MODULES=(('recovery.deploy.argus_bootstrap_loader',LOADER),
         ('recovery.deploy.argus_window_artifacts','recovery/deploy/argus_window_artifacts.py'),
         ('recovery.argus_report_provision','recovery/argus_report_provision.py'),
         ('recovery.argus_watchtower_admin','recovery/argus_watchtower_admin.py'),
         ('recovery.argus_watchtower_provision','recovery/argus_watchtower_provision.py'),
         ('recovery.argus_window_coordinator','recovery/argus_window_coordinator.py'),
         ('recovery.argus_private_provisioning','recovery/argus_private_provisioning.py'))
SIDECAR_FILES={LOADER,*(path for _,path in MODULES)}


def require(ok,reason):
    if not ok:raise ValueError(reason)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def protected(path,*,directory=False):
    path=Path(path)
    for parent in path.parents:
        st=parent.lstat()
        require(not parent.is_symlink() and stat.S_ISDIR(st.st_mode) and st.st_uid==0
                and not st.st_mode&0o022,'bootstrap_parent_unprotected')
    st=path.lstat()
    require(not path.is_symlink() and st.st_uid==0 and not st.st_mode&0o022
            and (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)),
            'bootstrap_path_unprotected')
    if not directory:require(st.st_nlink==1 and st.st_size<=1000000,'bootstrap_file_unbounded')


def read_verified(path,digest):
    require(re.fullmatch('[0-9a-f]{64}',str(digest)),'bootstrap_missing_hash')
    protected(path);raw=Path(path).read_bytes()
    require(sha(raw)==digest,'bootstrap_hash_drift')
    return raw


def actual_role(role):
    require(role in ROOTS and os.geteuid()==0,'bootstrap_actual_root_role_required')
    hostname,name,uid,home=ACCOUNTS[role];account=pwd.getpwnam(name)
    require(socket.gethostname()==hostname and (account.pw_uid,account.pw_dir)==(uid,home),
            'bootstrap_actual_host_account_drift')


def verified_plan(role,tools_commit,tools_manifest_sha256,installed_manifest_sha256):
    actual_role(role)
    require(re.fullmatch('[0-9a-f]{40}',str(tools_commit)),'bootstrap_tools_commit_invalid')
    root=ROOTS[role];tools=TOOLS_PARENT/tools_commit
    protected(root,directory=True);protected(tools,directory=True)
    require(Path(__file__).resolve()==tools/LOADER,'bootstrap_loader_location_drift')
    manifest=json.loads(read_verified(tools/'TOOLS-INSTALLATION.json',tools_manifest_sha256))
    require(isinstance(manifest,dict) and set(manifest)=={'commit','source_sha256'}
            and manifest['commit']==tools_commit and isinstance(manifest['source_sha256'],dict)
            and set(manifest['source_sha256'])==SIDECAR_FILES,'bootstrap_sidecar_manifest_invalid')
    sidecar_bytes={name:read_verified(tools/name,digest) for name,digest in manifest['source_sha256'].items()}
    actual_sidecar=set()
    for path in tools.rglob('*'):
        if path.is_dir():protected(path,directory=True)
        else:
            protected(path);actual_sidecar.add(str(path.relative_to(tools)))
    require(actual_sidecar==SIDECAR_FILES|{'TOOLS-INSTALLATION.json'},'bootstrap_unexpected_sidecar_file')
    installed=json.loads(read_verified(root/INSTALL_NAMES[role],installed_manifest_sha256))
    require(isinstance(installed,dict) and installed.get('candidate_commit')==CANDIDATE
            and installed.get('archive_sha256')==ARCHIVE,'bootstrap_installed_identity_drift')
    if role=='argus':
        require(installed.get('source_root')==str(root),'bootstrap_installed_root_drift')
        files=installed.get('file_hashes')
    else:
        require(set(installed)=={'role','candidate_commit','archive_sha256','source_root','file_hashes'}
                and installed.get('role')=='watchtower-admin' and installed.get('source_root')==str(root),
                'bootstrap_installed_role_drift')
        files=installed.get('file_hashes')
    require(isinstance(files,dict) and len(files)==319,'bootstrap_complete_runtime_manifest_required')
    for name,digest in files.items():
        path=PurePosixPath(name)
        require(isinstance(name,str) and not path.is_absolute() and '..' not in path.parts
                and path.parts[0] in {'bridge','recovery'} and str(path)==name,'bootstrap_runtime_manifest_path_invalid')
        read_verified(root/name,digest)
    for path in root.rglob('*'):
        if path.is_dir():protected(path,directory=True)
        elif path.suffix in {'.py','.pyc','.pyo','.so'}:
            require(str(path.relative_to(root)) in files,'bootstrap_unmanifested_importable_file')
            protected(path)
    return root,tools,files,manifest['source_sha256'],sidecar_bytes


def load(role,tools_commit,*,tools_manifest_sha256,installed_manifest_sha256):
    root,tools,files,sidecar,sidecar_bytes=verified_plan(role,tools_commit,tools_manifest_sha256,installed_manifest_sha256)
    # Refuse an already imported checkout/sidecar package before touching sys.path.
    for name,module in list(sys.modules.items()):
        if name=='recovery' or name.startswith('recovery.'):
            origin=getattr(module,'__file__',None)
            namespace=(name=='recovery.deploy' and list(getattr(module,'__path__',[]))==[str(root/'recovery/deploy')])
            require(namespace if origin is None else Path(origin).resolve().is_relative_to(root),
                    'bootstrap_foreign_runtime_already_imported')
    sys.path[:]=[str(root),*(entry for entry in sys.path if entry and entry!='.' and entry!=str(root))]
    package=importlib.import_module('recovery');deploy=importlib.import_module('recovery.deploy')
    require(list(package.__path__)==[str(root/'recovery')] and list(deploy.__path__)==[str(root/'recovery/deploy')],
            'bootstrap_package_path_drift')
    loaded={}
    for name,relative in MODULES:
        target=tools/relative
        require(target.read_bytes()==sidecar_bytes[relative],'bootstrap_sidecar_changed_before_import')
        spec=importlib.util.spec_from_file_location(name,target)
        require(spec is not None and spec.loader is not None,'bootstrap_sidecar_spec_invalid')
        module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module
        spec.loader.exec_module(module)
        parent,attribute=name.rsplit('.',1)
        setattr(importlib.import_module(parent),attribute,module)
        require(Path(module.__file__).resolve()==target,'bootstrap_sidecar_import_drift')
        loaded[attribute]=module
    for name in ('argus_startup_runtime','argus_access_cleanup','argus_normal_transport'):
        module=importlib.import_module('recovery.'+name)
        require(Path(module.__file__).resolve()==root/'recovery'/(name+'.py'),'bootstrap_base_runtime_import_drift')
    receipt={'checked':True,'role':role,'candidate_commit':CANDIDATE,'tools_commit':tools_commit,
        'candidate_root':str(root),'tools_root':str(tools),'runtime_file_count':len(files),
        'tools_manifest_sha256':tools_manifest_sha256,'installed_manifest_sha256':installed_manifest_sha256,
        'sidecar_source_sha256':sidecar,'base_runtime_preserved':True,'provisioning_performed':False}
    return {'modules':loaded,'receipt':receipt}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role',choices=ROOTS,required=True);parser.add_argument('--tools-commit',required=True)
    parser.add_argument('--tools-manifest-sha256',required=True);parser.add_argument('--installed-manifest-sha256',required=True)
    group=parser.add_mutually_exclusive_group(required=True);group.add_argument('--check',action='store_true')
    group.add_argument('--attest-local',action='store_true');group.add_argument('--private-endpoint',action='store_true')
    group.add_argument('--execute-watchtower-cleanup',action='store_true')
    parser.add_argument('--plan-id')
    args=parser.parse_args()
    bundle=load(args.role,args.tools_commit,tools_manifest_sha256=args.tools_manifest_sha256,
                installed_manifest_sha256=args.installed_manifest_sha256)
    if args.private_endpoint:
        require(isinstance(args.plan_id,str) and str(uuid.UUID(args.plan_id))==args.plan_id,'bootstrap_plan_required')
        status=bundle['modules']['argus_private_provisioning'].endpoint(args.role,args.plan_id,bundle['modules'],bootstrap_receipt=bundle['receipt'])
        require(type(status) is int and 0<=status<=125,'bootstrap_endpoint_status_invalid')
        return status
    if args.execute_watchtower_cleanup:
        require(args.role=='watchtower' and isinstance(args.plan_id,str)
            and str(uuid.UUID(args.plan_id))==args.plan_id,'bootstrap_watchtower_cleanup_only')
        result=bundle['modules']['argus_watchtower_admin'].execute_cleanup(args.plan_id,bundle['receipt'])
        print(json.dumps(result,sort_keys=True));return 0 if result.get('credentials_revoked') else 2
    if args.check:result=bundle['receipt']
    else:
        require(isinstance(args.plan_id,str),'bootstrap_plan_required')
        result=bundle['modules']['argus_window_coordinator'].attest_local(args.role,args.plan_id,args.tools_commit)
    print(json.dumps(result,sort_keys=True));return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print('{"checked":false,"reason":"bootstrap_verification_failed"}')
        raise SystemExit(2)
