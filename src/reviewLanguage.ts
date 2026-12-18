import { createContext, useContext } from 'react'

// The reader translates its own controls. Stored programs, logs, SQL and data
// stay byte-identical in either language.
export const ReviewLanguage = createContext<'en' | 'zh'>('en')

const labels: Record<string,string> = {
  'Checks passed':'验证通过', 'Available with suggestions':'可用，有优化建议', 'Repair required':'需要修复',
  'Expected marks':'预期图元', 'Rows bound':'已绑定数据行', 'Not recorded':'未记录', rows:'行',
  Nulls:'空值', Missing:'缺失字段', 'Verification notes':'验证备注',
  Split:'分栏', 'Left chart width':'左图宽度',
  'Visible marks':'可见图元', 'Label overlap pairs':'标签重叠对数',
  'Horizontal scroll (px)':'横向溢出（像素）', 'Clipped labels':'裁切标签',
  'Smoothed discrete values':'离散数据被平滑', 'Unmarked truncated axis':'截断轴缺少标注',
  'Pointer selection':'指针选择', 'Keyboard selection':'键盘选择', Tooltip:'悬浮提示',
  'Edge crossings':'交叉边对', 'Node–edge occlusions':'节点与边遮挡', 'Ambiguous length':'歧义长度占比',
  'Largest component area':'主连通块包围盒占比', 'Direct names':'图内可见名称',
  'Overlapping node pairs':'重叠节点对', 'Label–edge occlusions':'标签与边遮挡',
  'Equal-width ink (px)':'等宽线覆盖像素', 'Weighted ink (px)':'加权线覆盖像素',
  Detour:'路径绕行比', Stress:'应力', 'Measured viewport':'测量视口', 'Saved viewport':'测量尺寸',
  'Equal-width ink vs reference':'等宽线墨水比', 'Weighted ink vs reference':'加权线墨水比',
  'Ink reference':'墨水比参考版本', 'Encoding checks':'编码反读', Pass:'通过', Failed:'未通过',
  'No flags in this test':'该尺寸未触发警告', 'Compare saved metrics':'比较保存的指标',
  Metrics:'指标', 'Measurement differences':'指标变化', 'Saved metrics':'已保存的指标',
  Metric:'指标', Previous:'上一版', Current:'这一版', Change:'变化',
  'Ink relative to previous · Equal width':'与上一版相比的墨水比 · 等宽线', Weighted:'加权线',
  Yes:'是', No:'否', Changed:'有变化', Same:'相同',
  'Missing viewport measurements':'缺少视口数据', 'Different data':'数据不同',
  'Different measurement settings':'测量设置不同',
  'Different graph roles or measurement settings':'关系字段或测量设置不同',
  'Different reference version':'参考版本不同',
  'no difference calculated':'不计算差值', 'Differences withheld.':'不计算差值。',
  'Saved preflight measurements. Changes to the displayed figures do not update these values.':'以下数字来自生成时的浏览器检查，当前交互不会改动它们。',
  'Change = current − previous. pp = percentage points.':'变化量为这一版减去上一版。pp 表示百分点。',
  'node edge occlusion':'节点与边遮挡', 'label edge occlusion':'标签与边遮挡',
  'category overload':'类别较多', 'node overlap':'节点重叠', 'label overlap':'标签重叠',
  contrast:'对白底的对比度偏低', 'color collision':'颜色接近', 'edge crossings':'边交叉较多',
  'edge hit miss':'抽查的边不易点中', 'label clipping':'标签裁切', ambiguity:'路径歧义偏高',
  'small component':'主连通块偏小','missing direct names':'可见名称不足','horizontal scroll':'横向溢出',
}

function translate(value:string) {
  if(value.startsWith('Coverage · ')) return value.replace('Coverage · ', '覆盖率 · ')
  return Object.hasOwn(labels,value) ? labels[value] : value
}

const english = (value:string) => value
export function useReviewText() {
  return useContext(ReviewLanguage)==='zh' ? translate : english
}
