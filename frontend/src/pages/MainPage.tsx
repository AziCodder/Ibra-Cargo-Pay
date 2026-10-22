import { useState } from 'react';
import { Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Layout, Menu, Tooltip, Button, Drawer, Grid, theme } from 'antd';
import {
  DatabaseOutlined,
  DollarOutlined,
  EditOutlined,
  FolderOutlined,
  HomeOutlined,
  LogoutOutlined,
  MenuOutlined,
  MoonOutlined,
  PlusOutlined,
  SunOutlined,
  TagsOutlined,
} from '@ant-design/icons';
import { useQuery } from '@tanstack/react-query';
import { getUncategorizedCount, listCategories } from '../api/categories';
import AddCategoryModal from '../components/Categories/AddCategoryModal';
import EditCategoryModal from '../components/Categories/EditCategoryModal';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import type { Category } from '../types';

const CATEGORIES_KEY = 'categories';
const ADD_CATEGORY_KEY = 'add-category';
const UNCATEGORIZED_PATH = '/categories/uncategorized';

const { Sider, Content, Header } = Layout;
const { useToken } = theme;
const { useBreakpoint } = Grid;

export default function MainPage() {
  const { user, isAdmin, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { mode, toggle } = useTheme();
  const { token } = useToken();
  const screens = useBreakpoint();
  const isMobile = !screens.lg; // ≤ 991px
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [addCategoryOpen, setAddCategoryOpen] = useState(false);
  const [editCategory, setEditCategory] = useState<Category | null>(null);
  const [openKeys, setOpenKeys] = useState<string[]>(
    location.pathname.startsWith('/categories/') ? [CATEGORIES_KEY] : [],
  );

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: listCategories,
  });
  // Ключ под префиксом 'categories': любая инвалидация категорий обновляет и этот счётчик
  const { data: uncategorizedCount = 0 } = useQuery({
    queryKey: ['categories', 'uncategorized'],
    queryFn: getUncategorizedCount,
  });

  // Клиент — сразу редирект на проекты
  if (user?.role === 'client' && location.pathname === '/') {
    return <Navigate to="/projects" replace />;
  }

  const menuItems = [
    ...(isAdmin
      ? [
          {
            key: '/',
            icon: <HomeOutlined />,
            label: 'Главная',
          },
          {
            key: '/database',
            icon: <DatabaseOutlined />,
            label: 'База данных',
          },
        ]
      : []),
    {
      key: '/projects',
      icon: <FolderOutlined />,
      label: 'Проекты',
    },
    {
      key: '/open-payments',
      icon: <DollarOutlined />,
      label: 'Оплаты в работе',
    },
    {
      key: CATEGORIES_KEY,
      icon: <TagsOutlined />,
      label: 'Категории',
      children: [
        ...categories.map((c) => ({
          key: `/categories/${c.id}`,
          label: (
            <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span
                style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis' }}
                title={c.name}
              >
                {c.name}
              </span>
              <span style={{ color: token.colorTextTertiary }}>{c.project_count}</span>
              {/* Переименование/удаление затрагивает все проекты — только админ */}
              {isAdmin && (
                <Button
                  type="text"
                  size="small"
                  className="category-edit-btn"
                  icon={<EditOutlined />}
                  aria-label={`Редактировать категорию «${c.name}»`}
                  onClick={(e) => {
                    e.stopPropagation();
                    setEditCategory(c);
                    if (isMobile) setDrawerOpen(false);
                  }}
                />
              )}
            </span>
          ),
        })),
        {
          key: UNCATEGORIZED_PATH,
          label: (
            <span style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
              <span>Без категорий</span>
              <span style={{ color: token.colorTextTertiary }}>{uncategorizedCount}</span>
            </span>
          ),
        },
        {
          key: ADD_CATEGORY_KEY,
          icon: <PlusOutlined />,
          label: 'Доб. категорию',
        },
      ],
    },
  ];

  const selectedKey = location.pathname.startsWith('/database')
    ? '/database'
    : location.pathname.startsWith('/categories/')
      ? location.pathname
      : location.pathname.startsWith('/open-payments')
        ? '/open-payments'
        : location.pathname.startsWith('/projects')
          ? '/projects'
          : '/';

  const handleMenuClick = ({ key }: { key: string }) => {
    if (key === ADD_CATEGORY_KEY) {
      setAddCategoryOpen(true);
      if (isMobile) setDrawerOpen(false);
      return;
    }
    navigate(key);
    if (isMobile) setDrawerOpen(false);
  };

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  // ── Содержимое сайдбара (используется и в Sider, и в Drawer) ──
  const sidebarContent = (
    <>
      {/* Бренд */}
      <div
        style={{
          padding: '20px 20px 16px',
          borderBottom: `1px solid ${token.colorBorderSecondary}`,
          flexShrink: 0,
        }}
      >
        <div
          style={{
            fontWeight: 600,
            fontSize: 15,
            color: token.colorText,
            letterSpacing: '-0.01em',
          }}
        >
          Управление проектами
        </div>
        {user?.full_name && (
          <div
            style={{
              marginTop: 6,
              fontSize: 12,
              color: token.colorTextTertiary,
            }}
          >
            {user.full_name}
          </div>
        )}
      </div>

      {/* Меню (занимает всё доступное пространство) */}
      <div style={{ flex: 1, overflowY: 'auto', minHeight: 0 }}>
        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          openKeys={openKeys}
          onOpenChange={setOpenKeys}
          items={menuItems}
          onClick={handleMenuClick}
          style={{
            borderRight: 0,
            padding: '8px 10px',
            background: 'transparent',
          }}
        />
      </div>

      {/* Низ сайдбара: переключатель темы + выход */}
      <div
        style={{
          padding: '12px',
          borderTop: `1px solid ${token.colorBorderSecondary}`,
          display: 'flex',
          gap: 8,
          flexShrink: 0,
        }}
      >
        <Tooltip
          title={mode === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
          placement="top"
        >
          <Button
            icon={mode === 'dark' ? <SunOutlined /> : <MoonOutlined />}
            onClick={toggle}
            style={{ flex: 1 }}
          >
            {mode === 'dark' ? 'Светлая' : 'Тёмная'}
          </Button>
        </Tooltip>
        <Tooltip title="Выйти" placement="top">
          <Button
            danger
            icon={<LogoutOutlined />}
            onClick={handleLogout}
            aria-label="Выйти"
          />
        </Tooltip>
      </div>
    </>
  );

  const addCategoryModal = (
    <>
      <AddCategoryModal
        open={addCategoryOpen}
        onClose={() => setAddCategoryOpen(false)}
      />
      <EditCategoryModal
        category={editCategory}
        onClose={() => setEditCategory(null)}
        onDeleted={(c) => {
          // Удалили категорию, чей список сейчас открыт — страницы больше нет
          if (location.pathname === `/categories/${c.id}`) {
            navigate('/projects', { replace: true });
          }
        }}
      />
    </>
  );

  // ── Мобильный режим: top-bar с гамбургером + Drawer ──
  if (isMobile) {
    return (
      <Layout style={{ minHeight: '100vh' }}>
        <Header
          style={{
            position: 'sticky',
            top: 0,
            zIndex: 10,
            padding: '0 12px',
            background: token.colorBgContainer,
            borderBottom: `1px solid ${token.colorBorderSecondary}`,
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            height: 56,
            lineHeight: '56px',
          }}
        >
          <Button
            type="text"
            icon={<MenuOutlined />}
            onClick={() => setDrawerOpen(true)}
            aria-label="Открыть меню"
            style={{ fontSize: 18 }}
          />
          <div
            style={{
              fontWeight: 600,
              fontSize: 15,
              color: token.colorText,
              letterSpacing: '-0.01em',
            }}
          >
            Управление проектами
          </div>
        </Header>

        <Drawer
          placement="left"
          open={drawerOpen}
          onClose={() => setDrawerOpen(false)}
          width={Math.min(280, window.innerWidth - 48)}
          closable={false}
          className="app-mobile-drawer"
          styles={{
            body: {
              padding: 0,
              background: token.colorBgContainer,
              display: 'flex',
              flexDirection: 'column',
            },
            header: { display: 'none' },
          }}
        >
          {sidebarContent}
        </Drawer>

        <Content
          style={{
            background: token.colorBgLayout,
            minHeight: 'calc(100vh - 56px)',
          }}
        >
          <Outlet />
        </Content>
        {addCategoryModal}
      </Layout>
    );
  }

  // ── Десктопный режим ──
  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider
        theme={mode === 'dark' ? 'dark' : 'light'}
        width={232}
        style={{
          borderRight: `1px solid ${token.colorBorderSecondary}`,
          background: token.colorBgContainer,
        }}
      >
        {sidebarContent}
      </Sider>
      <Layout>
        <Content
          style={{
            background: token.colorBgLayout,
            minHeight: '100vh',
          }}
        >
          <Outlet />
        </Content>
      </Layout>
      {addCategoryModal}
    </Layout>
  );
}
