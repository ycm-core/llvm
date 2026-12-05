#!/usr/bin/env python3

import argparse
import contextlib
import glob
import os
import platform
import requests
import shutil
import subprocess
import sys
import tempfile
import tarfile
import hashlib
from distutils.spawn import find_executable
from io import BytesIO

import lzma

DIR_OF_THIS_SCRIPT = os.path.dirname( os.path.abspath( __file__ ) )


def OnWindows():
  return platform.system() == 'Windows'


def OnMac():
  return platform.system() == 'Darwin'


LLVM_DOWNLOAD_DATA = {
  'win32': {
    'url': 'https://github.com/llvm/llvm-project/releases/download/'
           'llvmorg-{llvm_version}/{llvm_package}',
    'format': 'nsis',
    'llvm_package': 'LLVM-{llvm_version}-{os_name}.exe',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd.exe' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'libclang.dll' ),
        os.path.join( 'lib', 'libclang.lib' ),
      ]
    }
  },
  'win64': {
    'url': 'https://github.com/llvm/llvm-project/releases/download/'
           'llvmorg-{llvm_version}/{llvm_package}',
    'format': 'nsis',
    'llvm_package': 'LLVM-{llvm_version}-{os_name}.exe',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd.exe' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'libclang.dll' ),
        os.path.join( 'lib', 'libclang.lib' ),
      ]
    }
  },
  'woa64': {
    'url': 'https://github.com/llvm/llvm-project/releases/download/'
           'llvmorg-{llvm_version}/{llvm_package}',
    'format': 'nsis',
    'llvm_package': 'LLVM-{llvm_version}-{os_name}.exe',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd.exe' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'libclang.dll' ),
        os.path.join( 'lib', 'libclang.lib' ),
      ]
    }
  },
  'x86_64-apple-darwin': {
    'url': 'https://github.com/ycm-core/llvm/'
           'releases/download/{llvm_version}/{llvm_package}',
    'format': 'lzma',
    'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'lib', 'libclang.dylib' ),
      ],
    }
  },
  'arm64-apple-darwin': {
    'url': 'https://github.com/ycm-core/llvm/'
           'releases/download/{llvm_version}/{llvm_package}',
    'format': 'lzma',
    'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'lib', 'libclang.dylib' ),
      ],
    }
  },
  'x86_64-unknown-linux-gnu': {
    'url': ( 'https://github.com/ycm-core/llvm/'
             'releases/download/{llvm_version}/{llvm_package}' ),
    'format': 'lzma',
    'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'lib', 'libclang.so*' ),
      ]
    }
  },
  # No longer support freebsd
  #
  # 'i386-unknown-freebsd13': {
  #   'url': 'https://github.com/llvm/llvm-project/releases/download/'
  #          'llvmorg-{llvm_version}/{llvm_package}',
  #   'format': 'lzma',
  #   'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
  #   'clangd_package': {
  #     'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
  #     'files_to_copy': [
  #       os.path.join( 'bin', 'clangd' ),
  #     ]
  #   },
  #   'libclang_package': {
  #     'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
  #     'files_to_copy': [
  #       os.path.join( 'lib', 'libclang.so*' ),
  #     ]
  #   }
  # },
  # 'amd64-unknown-freebsd13': {
  #   'url': 'https://github.com/llvm/llvm-project/releases/download/'
  #          'llvmorg-{llvm_version}/{llvm_package}',
  #   'format': 'lzma',
  #   'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
  #   'clangd_package': {
  #     'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
  #     'files_to_copy': [
  #       os.path.join( 'bin', 'clangd' ),
  #     ]
  #   },
  #   'libclang_package': {
  #     'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
  #     'files_to_copy': [
  #       os.path.join( 'lib', 'libclang.so*' ),
  #     ]
  #   }
  # },
  'aarch64-linux-gnu': {
    'url': ( 'https://github.com/ycm-core/llvm/'
             'releases/download/{llvm_version}/{llvm_package}' ),
    'format': 'lzma',
    'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'lib', 'libclang.so*' ),
      ]
    }
  },
  'armv7a-linux-gnueabihf': {
    'url': ( 'https://github.com/ycm-core/llvm/'
             'releases/download/{llvm_version}/{llvm_package}' ),
    'format': 'lzma',
    'llvm_package': 'clang+llvm-{llvm_version}-{os_name}.tar.xz',
    'clangd_package': {
      'name': 'clangd-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'bin', 'clangd' ),
      ]
    },
    'libclang_package': {
      'name': 'libclang-{llvm_version}-{os_name}.tar.bz2',
      'files_to_copy': [
        os.path.join( 'lib', 'libclang.so*' ),
      ]
    }
  },
}


@contextlib.contextmanager
def TemporaryDirectory( keep_temp ):
  temp_dir = tempfile.mkdtemp()
  try:
    yield temp_dir
  finally:
    if keep_temp:
      print( "*** Please delete temp dir: {}".format( temp_dir ) )
    else:
      shutil.rmtree( temp_dir )


def DownloadClangLicense( version, destination ):
  print( 'Downloading license...' )
  # We get the license from 14.0 as that's the last time it was published
  request = requests.get( 'https://releases.llvm.org/14.0.0/LICENSE.TXT',
                          stream = True )
  request.raise_for_status()

  file_name = os.path.join( destination, 'LICENSE.TXT' )
  with open( file_name, 'wb' ) as f:
    f.write( request.content )

  return file_name


def Download( url ):
  print( 'Downloading {}'.format( url.rsplit( '/', 1 )[ -1 ] ) )
  request = requests.get( url, stream=True )
  request.raise_for_status()
  content = request.content
  return content


def ExtractTar( uncompressed_data, destination ):
  with tarfile.TarFile( fileobj=uncompressed_data, mode='r' ) as tar_file:
    a_member = tar_file.getmembers()[ 0 ]
    tar_file.extractall( destination )

  # Determine the directory name
  return os.path.join( destination, a_member.name.split( '/' )[ 0 ] )


def ExtractLZMA( compressed_data, destination ):
  uncompressed_data = BytesIO( lzma.decompress( compressed_data ) )
  return ExtractTar( uncompressed_data, destination )


def Extract7Z( llvm_package, archive, destination ):
  # Extract with appropriate tool
  if OnWindows():
    import winreg

    with winreg.OpenKey( winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE\\7-Zip' ) as key:
      executable = os.path.join( winreg.QueryValueEx( key, "Path" )[ 0 ],
                                 '7z.exe' )
  elif OnMac():
    # p7zip is available from homebrew (brew install p7zip)
    executable = find_executable( '7z' )
  else:
    # On Linux, p7zip 16.02 is required.
    # apt-get install p7zip-full
    executable = find_executable( '7z' )

  command = [
    executable,
    '-y',
    'x',
    archive,
    '-o' + destination
  ]

  # Silence 7-Zip output.
  subprocess.check_call( command, stdout = subprocess.PIPE )

  return destination


def MakeBundle( files_to_copy,
                license_file_name,
                source_dir,
                bundle_file_name,
                hashes,
                version ):
  archive_name = os.path.basename( bundle_file_name )
  print( 'Bundling files to {}'.format( archive_name ) )
  with tarfile.open( name=bundle_file_name, mode='w:bz2' ) as tar_file:
    tar_file.add( license_file_name, arcname='LICENSE.TXT' )
    for item in files_to_copy:
      for name in glob.glob( os.path.join( source_dir, item ) ):
        temp, tail = os.path.split( name )
        file_name = os.path.join( os.path.split( temp )[ 1 ], tail )
        if not os.path.exists( name ):
          raise RuntimeError( 'File {} does not exist.'.format( name ) )
        tar_file.add( name = name, arcname = file_name )

  sys.stdout.write( 'Calculating checksum: ' )
  with open( bundle_file_name, 'rb' ) as f:
    hashes[ archive_name ] = hashlib.sha256( f.read() ).hexdigest()
    print( hashes[ archive_name ] )


def UploadBundleToGithub( user_name,
                          api_token,
                          org,
                          os_name,
                          version,
                          bundle_file_name ):
  # Uploading large assets via raw `requests.put` to uploads.github.com is
  # prone to SSLEOFError on GitHub-hosted runners (stale TLS/urllib3
  # combination mishandling the streamed body). The `gh` CLI, preinstalled
  # on GitHub-hosted runners, uploads assets far more reliably and supports
  # overwriting an existing asset of the same name via --clobber.
  repo = '{}/llvm'.format( org )
  env = os.environ.copy()
  env[ 'GH_TOKEN' ] = api_token

  print( 'Uploading to github...' )
  try:
    subprocess.run(
      [ 'gh', 'release', 'upload', version, bundle_file_name,
        '--repo', repo, '--clobber' ],
      env = env, check = True )
  except subprocess.CalledProcessError as e:
    sys.exit( 'Uploading to github failed: {}'.format( e ) )


def ParseArguments():
  parser = argparse.ArgumentParser()

  parser.add_argument( 'version', action='store',
                       help = 'The LLVM version' )

  parser.add_argument( '--gh-user', action='store',
                       help = 'GitHub user name. Defaults to environment '
                              'variable: GITHUB_USERNAME' )
  parser.add_argument( '--gh-token', action='store',
                       help = 'GitHub api token. Defaults to environment '
                              'variable: GITHUB_TOKEN.' )
  parser.add_argument( '--gh-org', action='store',
                       help = 'GitHub organization to which '
                              'the archive will be uploaded to. Defaults '
                              'to environement variable: '
                              'GITHUB_REPOSITORY_OWNER' )
  parser.add_argument( '--from-cache', action='store',
                       help = 'Use the clang packages from this dir. Useful '
                              'if releases.llvm.org is unreliable.' )
  parser.add_argument( '--output-dir', action='store',
                       help = 'For testing, directory to put bundles in.' )
  parser.add_argument( '--no-upload', action='store_true',
                       help = "For testing, just build the bundles; don't "
                              "upload to github. Useful with --output-dir." )
  parser.add_argument( '--keep-temp', action='store_true',
                       help = "For testing, don't delete the temp dir" )

  parser.add_argument( '--only',
                       action='append',
                       help = "only this arch" )

  args = parser.parse_args()

  if not args.gh_user:
    if 'GITHUB_USERNAME' not in os.environ:
      sys.exit( 'ERROR: Must specify either --gh-user or '
                'GITHUB_USERNAME in environment' )
    args.gh_user = os.environ[ 'GITHUB_USERNAME' ]

  if not args.gh_org:
    if 'GITHUB_REPOSITORY_OWNER' not in os.environ:
      sys.exit( 'ERROR: Must specify either --gh-org or '
                'GITHUB_REPOSITORY_OWNER in environment' )
    args.gh_org = os.environ[ 'GITHUB_REPOSITORY_OWNER' ]


  if not args.gh_token:
    if 'GITHUB_TOKEN' not in os.environ:
      sys.exit( 'ERROR: Must specify either --gh-token or '
                'GITHUB_TOKEN in environment' )
    args.gh_token = os.environ[ 'GITHUB_TOKEN' ]

  return args


def PrepareBundleBuiltIn( extract_fun,
                          cache_dir,
                          llvm_package,
                          download_url,
                          temp_dir ):
  package_dir = None
  if cache_dir:
    archive = os.path.join( cache_dir, llvm_package )
    try:
      with open( archive, 'rb' ) as f:
        print( 'Extracting cached {}'.format( llvm_package ) )
        package_dir = extract_fun( f.read(), temp_dir )
    except IOError:
      pass

  if not package_dir:
    compressed_data = Download( download_url )
    if cache_dir:
      try:
        archive = os.path.join( cache_dir, llvm_package )
        with open( archive, 'wb' ) as f:
          f.write( compressed_data )
      except IOError as e:
        print( "Unable to write cache file: {}".format( e.message ) )
        pass

    print( 'Extracting {}'.format( llvm_package ) )
    package_dir = extract_fun( compressed_data, temp_dir )

  return package_dir


def PrepareBundleLZMA( cache_dir, llvm_package, download_url, temp_dir ):
  return PrepareBundleBuiltIn( ExtractLZMA,
                               cache_dir,
                               llvm_package,
                               download_url,
                               temp_dir )


def ExtractMSI( archive, destination ):
  # apt-get install msitools / brew install msitools
  executable = find_executable( 'msiextract' )
  if not executable:
    raise RuntimeError( 'msiextract (from msitools) is required to extract '
                        f'{ archive }' )
  subprocess.check_call( [ executable, '-C', destination, archive ],
                         stdout = subprocess.PIPE )

  # The files are under the install directory, e.g. "Program Files/LLVM", so
  # find the directory containing bin/
  for root, dirs, files in os.walk( destination ):
    if 'bin' in dirs and os.path.isdir( os.path.join( root, 'bin' ) ):
      return root
  raise RuntimeError( f'No bin directory found in { archive }' )


def PrepareBundleNSIS( cache_dir, llvm_package, download_url, temp_dir ):
  archive = None
  if cache_dir:
    archive = os.path.join( cache_dir, llvm_package )
    if os.path.exists( archive ):
      print( 'Extracting cached {}'.format( llvm_package ) )
    else:
      archive = None

  if not archive:
    compressed_data = Download( download_url )
    dest_dir = cache_dir if cache_dir else temp_dir
    archive = os.path.join( dest_dir, llvm_package )
    with open( archive, 'wb' ) as f:
      f.write( compressed_data )
    print( 'Extracting {}'.format( llvm_package ) )

  if archive.endswith( '.msi' ):
    return ExtractMSI( archive, temp_dir )
  return Extract7Z( llvm_package, archive, temp_dir )


def BundleAndUpload( args, temp_dir, output_dir, os_name, download_data,
                     license_file_name, hashes ):
  llvm_package = download_data[ 'llvm_package' ].format(
    os_name = os_name,
    llvm_version = args.version )
  download_url = download_data[ 'url' ].format( llvm_version = args.version,
                                                llvm_package = llvm_package )

  temp_dir = os.path.join( temp_dir, os_name )
  os.makedirs( temp_dir )

  try:
    if download_data[ 'format' ] == 'lzma':
      package_dir = PrepareBundleLZMA( args.from_cache,
                                       llvm_package,
                                       download_url,
                                       temp_dir )
    elif download_data[ 'format' ] == 'nsis':
      try:
        package_dir = PrepareBundleNSIS( args.from_cache,
                                         llvm_package,
                                         download_url,
                                         temp_dir )
      except requests.exceptions.HTTPError as error:
        # Since LLVM 23 (or so), the Windows installers are MSIs
        if error.response.status_code != 404:
          raise
        llvm_package = os.path.splitext( llvm_package )[ 0 ] + '.msi'
        download_url = download_data[ 'url' ].format(
          llvm_version = args.version,
          llvm_package = llvm_package )
        package_dir = PrepareBundleNSIS( args.from_cache,
                                         llvm_package,
                                         download_url,
                                         temp_dir )
    else:
      raise AssertionError( 'Format not yet implemented: {}'.format(
        download_data[ 'format' ] ) )
  except requests.exceptions.HTTPError as error:
    if error.response.status_code != 404:
      raise
    print( 'Cannot download {}'.format( llvm_package ) )
    return

  for binary in [ 'libclang', 'clangd' ]:
    package_name = binary + '_package'
    archive_name = download_data[ package_name ][ 'name' ].format(
      os_name = os_name,
      llvm_version = args.version )
    archive_path = os.path.join( output_dir, archive_name )

    MakeBundle( download_data[ package_name ][ 'files_to_copy' ],
                license_file_name,
                package_dir,
                archive_path,
                hashes,
                args.version )

    if not args.no_upload:
      UploadBundleToGithub( args.gh_user,
                            args.gh_token,
                            args.gh_org,
                            os_name,
                            args.version,
                            archive_path )

  # GHA's drive space forces us to clean up as we go.
  if not args.keep_temp:
    shutil.rmtree( package_dir )


def Main():
  args = ParseArguments()

  output_dir = args.output_dir if args.output_dir else tempfile.mkdtemp()

  try:
    hashes = {}
    with TemporaryDirectory( args.keep_temp ) as temp_dir:
      license_file_name = DownloadClangLicense( args.version, temp_dir )
      for os_name, download_data in LLVM_DOWNLOAD_DATA.items():
        if not args.only or os_name in args.only:
          BundleAndUpload( args, temp_dir, output_dir, os_name, download_data,
                           license_file_name, hashes )
  finally:
    if not args.output_dir:
      shutil.rmtree( output_dir )

  for bundle_file_name, sha256 in hashes.items():
    print( 'Checksum for {}: {}'.format( bundle_file_name, sha256 ) )


if __name__ == "__main__":
  Main()
