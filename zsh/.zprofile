# /etc/zprofile の path_helper が .zshenv の PATH 順序を壊すため再読み込み
unset ZSHENV_LOADED
source ~/.zshenv
