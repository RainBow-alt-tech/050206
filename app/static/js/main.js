document.addEventListener('DOMContentLoaded', function() {
    
    // 自动关闭警告框
    setTimeout(function() {
        var alerts = document.querySelectorAll('.alert');
        alerts.forEach(function(alert) {
            var bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);
    
    // 图片预览功能
    var imageInputs = document.querySelectorAll('input[type="file"][accept*="image"]');
    imageInputs.forEach(function(input) {
        input.addEventListener('change', function(e) {
            if (e.target.files && e.target.files.length > 0) {
                // 可以在这里添加图片预览逻辑
            }
        });
    });
    
    // 确认删除对话框
    var deleteForms = document.querySelectorAll('form[onsubmit*="confirm"]');
    deleteForms.forEach(function(form) {
        form.addEventListener('submit', function(e) {
            // 确认逻辑已经在 onsubmit 属性中处理
        });
    });
    
    // 表单验证提示
    var forms = document.querySelectorAll('form');
    forms.forEach(function(form) {
        var submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn) {
            form.addEventListener('submit', function() {
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<i class="bi bi-hourglass-split"></i> 处理中...';
            });
        }
    });
    
    // 平滑滚动
    var scrollLinks = document.querySelectorAll('a[href^="#"]');
    scrollLinks.forEach(function(link) {
        link.addEventListener('click', function(e) {
            var href = this.getAttribute('href');
            if (href !== '#') {
                var target = document.querySelector(href);
                if (target) {
                    e.preventDefault();
                    target.scrollIntoView({
                        behavior: 'smooth',
                        block: 'start'
                    });
                }
            }
        });
    });
    
    // 导航栏高亮
    var currentPath = window.location.pathname;
    var navLinks = document.querySelectorAll('.navbar-nav .nav-link');
    navLinks.forEach(function(link) {
        var href = link.getAttribute('href');
        if (href && href !== '#' && currentPath.startsWith(href)) {
            link.classList.add('active');
        }
    });
    
    // 搜索框回车键提交
    var searchInputs = document.querySelectorAll('input[name="q"], input[name="search"]');
    searchInputs.forEach(function(input) {
        input.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                var form = input.closest('form');
                if (form) {
                    form.submit();
                }
            }
        });
    });
    
    console.log('在线圈书系统已加载');
});

// 通用工具函数
function formatDate(dateString) {
    var date = new Date(dateString);
    var year = date.getFullYear();
    var month = String(date.getMonth() + 1).padStart(2, '0');
    var day = String(date.getDate()).padStart(2, '0');
    var hours = String(date.getHours()).padStart(2, '0');
    var minutes = String(date.getMinutes()).padStart(2, '0');
    return year + '-' + month + '-' + day + ' ' + hours + ':' + minutes;
}

function timeAgo(dateString) {
    var seconds = Math.floor((new Date() - new Date(dateString)) / 1000);
    
    var interval = seconds / 31536000;
    if (interval > 1) return Math.floor(interval) + " 年前";
    
    interval = seconds / 2592000;
    if (interval > 1) return Math.floor(interval) + " 个月前";
    
    interval = seconds / 86400;
    if (interval > 1) return Math.floor(interval) + " 天前";
    
    interval = seconds / 3600;
    if (interval > 1) return Math.floor(interval) + " 小时前";
    
    interval = seconds / 60;
    if (interval > 1) return Math.floor(interval) + " 分钟前";
    
    return "刚刚";
}

function showToast(message, type) {
    var toastContainer = document.createElement('div');
    toastContainer.className = 'toast-container position-fixed bottom-0 end-0 p-3';
    toastContainer.style.zIndex = '9999';
    
    var toast = document.createElement('div');
    toast.className = 'toast align-items-center text-white bg-' + (type || 'primary');
    toast.setAttribute('role', 'alert');
    
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    
    toastContainer.appendChild(toast);
    document.body.appendChild(toastContainer);
    
    var bsToast = new bootstrap.Toast(toast, { autohide: true, delay: 3000 });
    bsToast.show();
}
