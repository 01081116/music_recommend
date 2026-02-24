from django.shortcuts import render, redirect
from index.models import *
from user.models import *
from .form import MyUserCreationForm
from django.db.models import Q
from django.contrib.auth import login, logout
from django.contrib.auth.hashers import check_password
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

from .models import MyUser


# 用户注册与登录
def loginView(request):
    user = MyUserCreationForm()
    tips = ""  # 初始化tips，避免未定义报错
    # 表单提交
    if request.method == 'POST':
        # 判断表单提交是用户登录还是用户注册
        # 用户登录
        if request.POST.get('loginUser', ''):
            loginUser = request.POST.get('loginUser', '')
            password = request.POST.get('password', '')
            if MyUser.objects.filter(Q(mobile=loginUser) | Q(username=loginUser)):
                user = MyUser.objects.filter(Q(mobile=loginUser) | Q(username=loginUser)).first()
                if check_password(password, user.password):
                    login(request, user)
                    request.session['username'] = loginUser
                    return redirect('/user/home/1.html')
                else:
                    tips = '密码错误'  # 恢复密码错误提示（原代码被注释/错误登录）
                    # 移除错误的自动登录逻辑
                    # login(request, user)
                    # request.session['username'] = loginUser
                    # return redirect('/user/home/1.html')
            else:
                tips = '用户不存在'
        # 用户注册
        else:
            user = MyUserCreationForm(request.POST)
            if user.is_valid():
                username = user.cleaned_data.get('username')
                mobile = user.cleaned_data.get('mobile')
                password1 = user.cleaned_data.get('password1')
                password2 = user.cleaned_data.get('password2')
                if password1 == password2:
                    user.save()
                    tips = '注册成功'
            else:
                if user.errors.get('username', ''):
                    tips = user.errors.get('username', '注册失败')
                else:
                    tips = user.errors.get('mobile', '注册失败')
    return render(request, 'user/login.html', locals())


# 用户中心
# 设置用户登录限制
@login_required(login_url='/user/login.html')
def homeView(request, page):
    # 热搜歌曲
    search_song = Dynamic.objects.select_related('song').order_by('-dynamic_search').all()[:4]

    # ========== 核心修改：分页数量从3改成10 ==========
    # 从Session获取播放列表
    song_info = request.session.get('play_list', [])
    # 关键：Paginator第二个参数改为10（每页显示10首歌）
    paginator = Paginator(song_info, 10)

    # 优化分页异常处理
    try:
        contacts = paginator.page(page)
    except PageNotAnInteger:
        # 如果页码不是整数，默认显示第1页
        contacts = paginator.page(1)
    except EmptyPage:
        # 如果页码超出范围，显示最后一页
        contacts = paginator.page(paginator.num_pages)

    # 传递当前登录用户对象到模板（确保模板中{{ user.username }}正常显示）
    user = request.user

    return render(request, 'user/home.html', locals())


# 退出登录
def logoutView(request):
    logout(request)
    # 清空session中的用户名，避免残留
    if 'username' in request.session:
        del request.session['username']
    return redirect('/')