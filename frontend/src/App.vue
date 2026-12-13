<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">育苗温室值守台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">温室技术员围绕育苗批次安排灌溉、巡检与病害处置，移栽和出圃都要凭确认过的记录交接。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "育苗批次", path: "/batch" }, { label: "苗床分区", path: "/bed" }, { label: "穴盘登记", path: "/tray" }, { label: "播种作业", path: "/sowing" }, { label: "灌溉计划", path: "/irrigation" }, { label: "施肥记录", path: "/fert" }, { label: "环境读数", path: "/climate" }, { label: "环境告警", path: "/alarm" }, { label: "巡检记录", path: "/patrol" }, { label: "病害上报", path: "/disease" }, { label: "嫁接记录", path: "/graft" }, { label: "移栽任务", path: "/transplant" }, { label: "炼苗安排", path: "/harden" }, { label: "抽样检测", path: "/sample" }, { label: "分级定等", path: "/grade" }, { label: "包装规格", path: "/pack" }, { label: "出圃交接", path: "/ship" }, { label: "值班交接", path: "/duty" }, { label: "种植计划", path: "/plan" }, { label: "追溯码", path: "/trace" }]
</script>
