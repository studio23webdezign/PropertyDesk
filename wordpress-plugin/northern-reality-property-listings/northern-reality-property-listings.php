<?php
/**
 * Plugin Name: Northern Reality Property Listings
 * Description: Independent DPG property importer, property catalogue, search and listing pages for Northern Reality Estate.
 * Version: 0.1.0
 * Author: Northern Reality Estate
 * Text Domain: nr-property-listings
 */
if (!defined('ABSPATH')) exit;

final class NR_Property_Listings {
    const VERSION = '0.1.0';
    const CPT = 'nr_property';
    const OPT = 'nrpl_settings';
    const SOURCE = 'https://www.dpgprop.co.za/results/agent/18431/';

    public function __construct() {
        add_action('init', [$this, 'register_content']);
        add_action('init', [$this, 'register_shortcodes']);
        add_action('admin_menu', [$this, 'admin_menu']);
        add_action('admin_post_nrpl_sync', [$this, 'handle_sync']);
        add_action('add_meta_boxes', [$this, 'meta_boxes']);
        add_action('save_post_' . self::CPT, [$this, 'save_meta'], 10, 2);
        add_filter('the_content', [$this, 'single_content']);
        add_filter('template_include', [$this, 'templates']);
        add_action('wp_enqueue_scripts', [$this, 'assets']);
    }

    public static function activate() {
        $self = new self();
        $self->register_content();
        flush_rewrite_rules();
        if (!get_option(self::OPT)) {
            add_option(self::OPT, ['agent_url' => self::SOURCE, 'max_pages' => 20, 'publish_new' => 1]);
        }
    }
    public static function deactivate() { flush_rewrite_rules(); }

    public function register_content() {
        register_post_type(self::CPT, [
            'labels' => ['name' => 'Properties', 'singular_name' => 'Property', 'add_new_item' => 'Add Property', 'edit_item' => 'Edit Property', 'all_items' => 'All Properties'],
            'public' => true, 'show_in_rest' => true, 'has_archive' => 'properties',
            'rewrite' => ['slug' => 'property', 'with_front' => false],
            'menu_icon' => 'dashicons-building', 'supports' => ['title','editor','thumbnail','excerpt'],
        ]);
        foreach (['nr_property_type'=>'Property Types','nr_location'=>'Locations','nr_offer'=>'Listing Status'] as $tax=>$label) {
            register_taxonomy($tax, self::CPT, ['labels'=>['name'=>$label,'singular_name'=>$label], 'public'=>true,'hierarchical'=>true,'show_in_rest'=>true,'rewrite'=>['slug'=>$tax]]);
        }
    }
    public function register_shortcodes() {
        add_shortcode('nr_property_search', [$this, 'search_shortcode']);
        add_shortcode('nr_featured_properties', [$this, 'featured_shortcode']);
    }
    public function assets() {
        if (is_singular(self::CPT) || is_post_type_archive(self::CPT) || is_page()) {
            wp_register_style('nrpl-inline', false, [], self::VERSION);
            wp_enqueue_style('nrpl-inline');
            wp_add_inline_style('nrpl-inline', '.nrpl-wrap{max-width:1200px;margin:24px auto;padding:0 16px}.nrpl-filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0 26px;padding:18px;background:#f6f7f8;border-radius:10px}.nrpl-filters input,.nrpl-filters select{width:100%;min-width:0;padding:11px;border:1px solid #d7dce1;border-radius:6px;background:#fff}.nrpl-filters button,.nrpl-button{background:#183b35;color:#fff;border:0;padding:12px 18px;border-radius:6px;text-decoration:none;cursor:pointer}.nrpl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(245px,1fr));gap:22px}.nrpl-card{border:1px solid #e6e8eb;border-radius:10px;overflow:hidden;background:#fff}.nrpl-card img{width:100%;height:210px;object-fit:cover;display:block}.nrpl-card-body{padding:15px}.nrpl-price{font-size:20px;font-weight:700;color:#183b35}.nrpl-muted{color:#68727d;font-size:14px}.nrpl-specs{display:flex;flex-wrap:wrap;gap:12px;margin-top:12px;font-size:13px}.nrpl-gallery{display:grid;grid-template-columns:2fr 1fr 1fr;gap:8px;margin:20px 0}.nrpl-gallery img{width:100%;height:190px;object-fit:cover;border-radius:7px}.nrpl-gallery img:first-child{grid-row:span 2;height:388px}.nrpl-detail-layout{display:grid;grid-template-columns:minmax(0,2fr) minmax(250px,1fr);gap:30px}.nrpl-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin:20px 0}.nrpl-fact{padding:13px;background:#f6f7f8;border-radius:7px}.nrpl-fact strong{display:block;font-size:18px}.nrpl-pagination{display:flex;gap:8px;margin:25px 0}.nrpl-pagination a,.nrpl-pagination span{padding:8px 12px;border:1px solid #ddd;border-radius:5px}@media(max-width:700px){.nrpl-detail-layout{grid-template-columns:1fr}.nrpl-gallery{grid-template-columns:1fr 1fr}.nrpl-gallery img:first-child{grid-row:auto;grid-column:span 2;height:260px}}');
        }
    }

    public function admin_menu() {
        add_submenu_page('edit.php?post_type='.self::CPT, 'DPG Import', 'DPG Import', 'manage_options', 'nrpl-import', [$this,'admin_page']);
    }
    public function admin_page() {
        if (!current_user_can('manage_options')) return;
        $s = wp_parse_args(get_option(self::OPT, []), ['agent_url'=>self::SOURCE,'max_pages'=>20,'publish_new'=>1]);
        ?>
        <div class="wrap"><h1>Northern Reality — DPG Import</h1>
        <p>Discover and synchronise listings directly from the DPG agent page. Existing properties are matched by DPG web reference / listing ID and updated instead of duplicated.</p>
        <?php if (!empty($_GET['nrpl_result'])): ?><div class="notice notice-success"><p><?php echo esc_html(sanitize_text_field(wp_unslash($_GET['nrpl_result']))); ?></p></div><?php endif; ?>
        <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
            <?php wp_nonce_field('nrpl_sync'); ?><input type="hidden" name="action" value="nrpl_sync">
            <table class="form-table"><tr><th>DPG agent listings URL</th><td><input class="regular-text" type="url" name="agent_url" value="<?php echo esc_attr($s['agent_url']); ?>"></td></tr>
            <tr><th>Maximum pages to scan</th><td><input type="number" min="1" max="100" name="max_pages" value="<?php echo esc_attr($s['max_pages']); ?>"></td></tr>
            <tr><th>New listings</th><td><label><input type="checkbox" name="publish_new" value="1" <?php checked($s['publish_new']); ?>> Publish imported listings immediately</label></td></tr></table>
            <?php submit_button('Start DPG synchronisation'); ?>
        </form>
        <hr><p><strong>Website display:</strong> create a WordPress page and add <code>[nr_property_search]</code>. Property archive: <code>/properties/</code>. Individual property pages use <code>/property/property-title/</code>.</p>
        <p>Importer stores downloaded photographs in the WordPress Media Library, assigns a featured image and keeps every successfully downloaded gallery image.</p>
        </div><?php
    }

    public function handle_sync() {
        if (!current_user_can('manage_options')) wp_die('Not authorised');
        check_admin_referer('nrpl_sync');
        $url = isset($_POST['agent_url']) ? esc_url_raw(wp_unslash($_POST['agent_url'])) : self::SOURCE;
        if (!$url || wp_parse_url($url, PHP_URL_HOST) !== 'www.dpgprop.co.za') wp_die('Please enter a valid DPG agent URL.');
        $max = max(1, min(100, absint($_POST['max_pages'] ?? 20)));
        $publish = !empty($_POST['publish_new']) ? 1 : 0;
        update_option(self::OPT, ['agent_url'=>$url,'max_pages'=>$max,'publish_new'=>$publish]);
        $result = $this->sync_agent($url, $max, $publish);
        $msg = sprintf('Sync finished. Found %d listing links; imported %d; updated %d; errors %d.', $result['found'], $result['created'], $result['updated'], $result['errors']);
        wp_safe_redirect(add_query_arg(['post_type'=>self::CPT,'page'=>'nrpl-import','nrpl_result'=>rawurlencode($msg)], admin_url('edit.php')));
        exit;
    }

    private function fetch_dom($url) {
        $r = wp_remote_get($url, ['timeout'=>35,'redirection'=>5,'user-agent'=>'Mozilla/5.0 (compatible; NorthernRealityPropertyImporter/0.1; +https://northernrealityestate.co.za/)','headers'=>['Accept'=>'text/html,application/xhtml+xml']]);
        if (is_wp_error($r) || wp_remote_retrieve_response_code($r) >= 400) return new WP_Error('nrpl_fetch', 'Could not fetch DPG page: '.$url);
        $html = wp_remote_retrieve_body($r);
        if (!$html) return new WP_Error('nrpl_empty', 'Empty response from DPG.');
        libxml_use_internal_errors(true);
        $dom = new DOMDocument();
        $dom->loadHTML('<?xml encoding="utf-8" ?>'.$html);
        libxml_clear_errors();
        return $dom;
    }
    private function xpath($dom) { return new DOMXPath($dom); }
    private function normalise_url($url, $base) {
        $url = trim(html_entity_decode($url));
        if (!$url) return '';
        if (strpos($url,'//')===0) return 'https:'.$url;
        if (strpos($url,'/')===0) return 'https://www.dpgprop.co.za'.$url;
        if (!preg_match('~^https?://~i',$url)) return '';
        return $url;
    }
    private function sync_agent($agent_url, $max_pages, $publish) {
        $links = [];
        for ($page=1; $page<=$max_pages; $page++) {
            $page_url = $page === 1 ? $agent_url : add_query_arg('page',$page,$agent_url);
            $dom = $this->fetch_dom($page_url);
            if (is_wp_error($dom)) { if ($page===1) return ['found'=>0,'created'=>0,'updated'=>0,'errors'=>1]; break; }
            $xp = $this->xpath($dom);
            foreach ($xp->query('//a[@href]') as $a) {
                $href = $this->normalise_url($a->getAttribute('href'), $page_url);
                if ($href && preg_match('~dpgprop\.co\.za/results/.+/(?:\d+)/?$~i',$href) && !preg_match('~/agent/|/agents/~',$href)) $links[rtrim($href,'/').'/'] = true;
            }
            if (count($links) && $page > 1 && count($xp->query('//a[contains(@href,"page=")]'))===0) break;
        }
        $stats = ['found'=>count($links),'created'=>0,'updated'=>0,'errors'=>0];
        foreach (array_keys($links) as $listing_url) {
            $data = $this->parse_listing($listing_url);
            if (is_wp_error($data) || empty($data['title'])) { $stats['errors']++; continue; }
            $existing = $this->find_existing($data);
            $postarr = ['post_type'=>self::CPT,'post_title'=>wp_strip_all_tags($data['title']),'post_content'=>$data['description'],'post_status'=>$existing ? get_post_status($existing) : ($publish ? 'publish':'draft')];
            if ($existing) { $postarr['ID']=$existing; $id=wp_update_post(wp_slash($postarr),true); }
            else { $id=wp_insert_post(wp_slash($postarr),true); }
            if (is_wp_error($id) || !$id) { $stats['errors']++; continue; }
            $this->save_listing_meta($id,$data);
            $this->assign_terms($id,$data);
            $this->import_images($id,$data['images']);
            if ($existing) $stats['updated']++; else $stats['created']++;
        }
        return $stats;
    }
    private function find_existing($data) {
        $key = !empty($data['web_ref']) ? $data['web_ref'] : $data['source_url'];
        $q = new WP_Query(['post_type'=>self::CPT,'post_status'=>'any','fields'=>'ids','posts_per_page'=>1,'meta_query'=>[['key'=>'_nrpl_unique','value'=>$key]]]);
        return $q->posts ? (int)$q->posts[0] : 0;
    }
    private function parse_listing($url) {
        $dom = $this->fetch_dom($url);
        if (is_wp_error($dom)) return $dom;
        $xp = $this->xpath($dom);
        $title = '';
        foreach (['//meta[@property="og:title"]/@content','//h1[1]'] as $q) { $n=$xp->query($q)->item(0); if ($n) { $title=trim($n->nodeValue); if ($title) break; } }
        $title = preg_replace('/\s*\|\s*Dormehl Phalane Property Group.*/i','',$title);
        $body = $xp->query('//body')->item(0);
        $text = $body ? preg_replace('/\s+/u',' ',trim($body->textContent)) : '';
        $get = function($pattern) use ($text) { return preg_match($pattern,$text,$m) ? trim($m[1]) : ''; };
        $price = $get('/\b(R\s?[\d,]+(?:\.\d{2})?|POA)\b/i');
        $webref = $get('/Web Ref\.?\s*([A-Z0-9\-]+)/i');
        $beds = $get('/(\d+(?:\.\d+)?)\s*Bed\b/i');
        $baths = $get('/(\d+(?:\.\d+)?)\s*Bath\b/i');
        $garages = $get('/(\d+(?:\.\d+)?)\s*(?:Parking|Garage)\b/i');
        $land = $get('/Land size\s*([0-9.,]+\s*(?:Ha|m²|m2))/i');
        $floor = $get('/Floor size\s*([0-9.,]+\s*(?:m²|m2))/i');
        $location = '';
        if (preg_match('/(?:^|\s)([A-Z][A-Za-z\' -]+,\s*[A-Z][A-Za-z\' -]+)(?:\s+Image: Google map|\s+Finance)/',$text,$m)) $location=trim($m[1]);
        $description = '';
        $main = $xp->query('//main')->item(0) ?: $body;
        if ($main) {
            foreach ($xp->query('.//script|.//style|.//nav|.//footer|.//form|.//*[contains(@class,"finance")]', $main) as $remove) $remove->parentNode->removeChild($remove);
            $description = $this->inner_html($main);
            if (strlen($description)>100000) $description=substr($description,0,100000);
        }
        $images = [];
        foreach ($xp->query('//meta[@property="og:image"]/@content | //img/@src | //img/@data-src | //img/@data-lazy-src | //source/@srcset') as $node) {
            $raw = trim(explode(' ', $node->nodeValue)[0]);
            $img = $this->normalise_url($raw,$url);
            if ($img && preg_match('/\.(?:jpe?g|png|webp)(?:\?|$)/i',$img) && !preg_match('/logo|icon|avatar|agent|placeholder/i',$img)) $images[$img]=true;
        }
        foreach ($xp->query('//script[@type="application/ld+json"]') as $script) {
            $json=json_decode($script->textContent,true);
            if (is_array($json)) $this->collect_json_images($json,$images,$url);
        }
        $id = $webref ?: (preg_match('~(\d+)/?$~',$url,$m) ? $m[1] : md5($url));
        return ['title'=>$title,'price'=>$price,'web_ref'=>$id,'source_url'=>$url,'description'=>$description,'beds'=>$beds,'baths'=>$baths,'garages'=>$garages,'land_size'=>$land,'floor_size'=>$floor,'location'=>$location,'images'=>array_keys($images)];
    }
    private function collect_json_images($value,&$images,$base) {
        if (!is_array($value)) return;
        foreach ($value as $k=>$v) {
            if (is_string($v) && in_array(strtolower((string)$k),['image','contenturl','thumbnailurl'],true)) {
                $u=$this->normalise_url($v,$base); if ($u && preg_match('/\.(?:jpe?g|png|webp)(?:\?|$)/i',$u)) $images[$u]=true;
            } elseif (is_array($v)) $this->collect_json_images($v,$images,$base);
        }
    }
    private function inner_html($node) {
        $html=''; foreach ($node->childNodes as $child) $html .= $node->ownerDocument->saveHTML($child); return $html;
    }
    private function save_listing_meta($id,$d) {
        $unique = $d['web_ref'] ?: $d['source_url'];
        update_post_meta($id,'_nrpl_unique',$unique);
        update_post_meta($id,'_nrpl_web_ref',$d['web_ref']);
        update_post_meta($id,'_nrpl_source_url',$d['source_url']);
        foreach (['price','beds','baths','garages','land_size','floor_size','location'] as $k) update_post_meta($id,'_nrpl_'.$k,sanitize_text_field($d[$k] ?? ''));
        update_post_meta($id,'_nrpl_price_numeric', preg_match('/[0-9]/', (string)$d['price']) ? (float)str_replace(',', '', preg_replace('/[^0-9,.]/', '', (string)$d['price'])) : 0);
    }
    private function assign_terms($id,$d) {
        if (!empty($d['location'])) wp_set_object_terms($id,[$d['location']],'nr_location',false);
        if (preg_match('/\b(Farm|House|Apartment|Vacant Land|Townhouse|Office|Retail|Warehouse|Smallholding|Lodge)\b/i',$d['title'],$m)) wp_set_object_terms($id,[ucwords(strtolower($m[1]))],'nr_property_type',false);
        if (preg_match('/\b(To Let|Rental|For Rent)\b/i',$d['title'],$m)) $offer='To Let'; elseif (stripos($d['title'],'Sold')!==false) $offer='Sold'; else $offer='For Sale';
        wp_set_object_terms($id,[$offer],'nr_offer',false);
    }
    private function import_images($post_id,$urls) {
        if (!$urls || !function_exists('media_handle_sideload')) require_once ABSPATH.'wp-admin/includes/media.php';
        require_once ABSPATH.'wp-admin/includes/file.php'; require_once ABSPATH.'wp-admin/includes/image.php';
        $ids = [];
        foreach ($urls as $url) {
            $exists = get_posts(['post_type'=>'attachment','post_status'=>'inherit','posts_per_page'=>1,'meta_key'=>'_nrpl_image_source','meta_value'=>$url,'fields'=>'ids']);
            if ($exists) { $ids[]=(int)$exists[0]; continue; }
            $tmp = download_url($url,30);
            if (is_wp_error($tmp)) continue;
            $name = sanitize_file_name(wp_basename((string)parse_url($url,PHP_URL_PATH)));
            if (!$name) $name='dpg-property-image.jpg';
            $file=['name'=>$name,'tmp_name'=>$tmp];
            $att=media_handle_sideload($file,$post_id);
            if (is_wp_error($att)) { @unlink($tmp); continue; }
            update_post_meta($att,'_nrpl_image_source',$url);
            $ids[]=(int)$att;
        }
        if ($ids) {
            set_post_thumbnail($post_id,$ids[0]);
            update_post_meta($post_id,'_nrpl_gallery_ids',array_values(array_unique($ids)));
        }
    }

    public function meta_boxes() {
        add_meta_box('nrpl_details','Property Details',[$this,'render_meta_box'],self::CPT,'normal','high');
    }
    public function render_meta_box($post) {
        wp_nonce_field('nrpl_save_meta','nrpl_meta_nonce');
        $fields=['price'=>'Price','location'=>'Location','beds'=>'Bedrooms','baths'=>'Bathrooms','garages'=>'Parking / Garages','land_size'=>'Land size','floor_size'=>'Floor size'];
        echo '<table class="form-table">';
        foreach ($fields as $key=>$label) { $v=get_post_meta($post->ID,'_nrpl_'.$key,true); echo '<tr><th><label for="nrpl_'.$key.'">'.esc_html($label).'</label></th><td><input class="regular-text" id="nrpl_'.$key.'" name="nrpl_'.$key.'" value="'.esc_attr($v).'"></td></tr>'; }
        echo '<tr><th>DPG source</th><td>'.esc_html(get_post_meta($post->ID,'_nrpl_source_url',true)).'</td></tr></table>';
        $gallery=get_post_meta($post->ID,'_nrpl_gallery_ids',true);
        if (is_array($gallery)) { echo '<p>Gallery images: '.count($gallery).' (managed in Media Library)</p>'; }
    }
    public function save_meta($post_id,$post) {
        if (!isset($_POST['nrpl_meta_nonce']) || !wp_verify_nonce(sanitize_text_field(wp_unslash($_POST['nrpl_meta_nonce'])),'nrpl_save_meta') || (defined('DOING_AUTOSAVE')&&DOING_AUTOSAVE) || !current_user_can('edit_post',$post_id)) return;
        foreach (['price','location','beds','baths','garages','land_size','floor_size'] as $k) if (isset($_POST['nrpl_'.$k])) update_post_meta($post_id,'_nrpl_'.$k,sanitize_text_field(wp_unslash($_POST['nrpl_'.$k])));
    }
    public function search_shortcode($atts=[]) {
        $filters=['q'=>sanitize_text_field(wp_unslash($_GET['nr_q']??'')),'location'=>sanitize_text_field(wp_unslash($_GET['nr_location']??'')),'type'=>sanitize_text_field(wp_unslash($_GET['nr_type']??'')),'offer'=>sanitize_text_field(wp_unslash($_GET['nr_offer']??'')),'min'=>absint($_GET['nr_min']??0),'max'=>absint($_GET['nr_max']??0),'beds'=>absint($_GET['nr_beds']??0)];
        $args=['post_type'=>self::CPT,'post_status'=>'publish','posts_per_page'=>12,'paged'=>max(1,get_query_var('paged')?:absint($_GET['nr_page']??1)),'s'=>$filters['q'],'meta_query'=>['relation'=>'AND']];
        if ($filters['location']) $args['tax_query'][]=['taxonomy'=>'nr_location','field'=>'name','terms'=>$filters['location']];
        if ($filters['type']) $args['tax_query'][]=['taxonomy'=>'nr_property_type','field'=>'name','terms'=>$filters['type']];
        if ($filters['offer']) $args['tax_query'][]=['taxonomy'=>'nr_offer','field'=>'name','terms'=>$filters['offer']];
        if ($filters['beds']) $args['meta_query'][]=['key'=>'_nrpl_beds','value'=>$filters['beds'],'compare'=>'>=','type'=>'NUMERIC'];
        if ($filters['min'] || $filters['max']) {
            $args['meta_query'][]=['key'=>'_nrpl_price_numeric','value'=>$filters['min']?:0,'compare'=>'>=','type'=>'NUMERIC'];
            if ($filters['max']) $args['meta_query'][]=['key'=>'_nrpl_price_numeric','value'=>$filters['max'],'compare'=>'<=','type'=>'NUMERIC'];
        }
        $q=new WP_Query($args);
        ob_start(); echo '<div class="nrpl-wrap"><form class="nrpl-filters" method="get">';
        echo '<input name="nr_q" placeholder="Keyword or suburb" value="'.esc_attr($filters['q']).'">';
        $this->taxonomy_select('nr_location','nr_location',$filters['location'],'All locations');
        $this->taxonomy_select('nr_property_type','nr_type',$filters['type'],'All property types');
        $this->taxonomy_select('nr_offer','nr_offer',$filters['offer'],'Sale or rental');
        echo '<input type="number" name="nr_min" placeholder="Min price (R)" value="'.($filters['min']?:'').'"><input type="number" name="nr_max" placeholder="Max price (R)" value="'.($filters['max']?:'').'"><select name="nr_beds"><option value="0">Any bedrooms</option>';
        for($i=1;$i<=10;$i++) echo '<option value="'.$i.'" '.selected($filters['beds'],$i,false).'>'.$i.'+ bedrooms</option>';
        echo '</select><button type="submit">Search properties</button></form>';
        echo '<p class="nrpl-muted">'.intval($q->found_posts).' properties found</p><div class="nrpl-grid">';
        if ($q->have_posts()) while($q->have_posts()) { $q->the_post(); $id=get_the_ID(); $thumb=get_the_post_thumbnail_url($id,'large'); $price=get_post_meta($id,'_nrpl_price',true); $loc=get_post_meta($id,'_nrpl_location',true); echo '<article class="nrpl-card"><a href="'.esc_url(get_permalink()).'">'.($thumb?'<img loading="lazy" src="'.esc_url($thumb).'" alt="'.esc_attr(get_the_title()).'">':'').'</a><div class="nrpl-card-body"><div class="nrpl-price">'.esc_html($price?:'Price on application').'</div><h3><a href="'.esc_url(get_permalink()).'">'.esc_html(get_the_title()).'</a></h3><div class="nrpl-muted">'.esc_html($loc).'</div><div class="nrpl-specs">';
        foreach(['beds'=>'Beds','baths'=>'Baths','garages'=>'Parking','land_size'=>'Land'] as $k=>$label) { $v=get_post_meta($id,'_nrpl_'.$k,true); if($v) echo '<span>'.esc_html($v).' '.esc_html($label).'</span>'; }
        echo '</div></div></article>'; }
        else echo '<p>No properties match those filters.</p>';
        echo '</div>';
        $big=999999999; $pagination=paginate_links(['base'=>str_replace($big,'%#%',esc_url(get_pagenum_link($big))),'format'=>'?nr_page=%#%','current'=>max(1,$args['paged']),'total'=>$q->max_num_pages,'type'=>'list']); if($pagination) echo '<div class="nrpl-pagination">'.$pagination.'</div>';
        echo '</div>'; wp_reset_postdata(); return ob_get_clean();
    }
    private function taxonomy_select($tax,$name,$selected,$placeholder) {
        echo '<select name="'.esc_attr($name).'"><option value="">'.esc_html($placeholder).'</option>';
        foreach(get_terms(['taxonomy'=>$tax,'hide_empty'=>true]) as $term) echo '<option value="'.esc_attr($term->name).'" '.selected($selected,$term->name,false).'>'.esc_html($term->name).'</option>';
        echo '</select>';
    }
    public function featured_shortcode($atts=[]) {
        $q=new WP_Query(['post_type'=>self::CPT,'post_status'=>'publish','posts_per_page'=>absint($atts['count']??6),'orderby'=>'date','order'=>'DESC']);
        ob_start(); echo '<div class="nrpl-wrap nrpl-grid">';
        while($q->have_posts()) { $q->the_post(); echo '<article class="nrpl-card"><a href="'.esc_url(get_permalink()).'">'.get_the_post_thumbnail(get_the_ID(),'large').'</a><div class="nrpl-card-body"><div class="nrpl-price">'.esc_html(get_post_meta(get_the_ID(),'_nrpl_price',true)).'</div><h3><a href="'.esc_url(get_permalink()).'">'.esc_html(get_the_title()).'</a></h3></div></article>'; }
        echo '</div>'; wp_reset_postdata(); return ob_get_clean();
    }
    public function single_content($content) {
        if (!is_singular(self::CPT) || !in_the_loop() || !is_main_query()) return $content;
        $id=get_the_ID(); $gallery=get_post_meta($id,'_nrpl_gallery_ids',true); $html='<div class="nrpl-wrap">';
        if (is_array($gallery) && $gallery) { $html.='<div class="nrpl-gallery">'; foreach($gallery as $att) { $img=wp_get_attachment_image_url($att,'large'); if($img) $html.='<a href="'.esc_url(wp_get_attachment_url($att)).'"><img loading="lazy" src="'.esc_url($img).'" alt="'.esc_attr(get_the_title()).'"></a>'; } $html.='</div>'; }
        $html.='<div class="nrpl-detail-layout"><div><div class="nrpl-price">'.esc_html(get_post_meta($id,'_nrpl_price',true)?:'Price on application').'</div><div class="nrpl-facts">';
        foreach(['beds'=>'Bedrooms','baths'=>'Bathrooms','garages'=>'Parking','land_size'=>'Land size','floor_size'=>'Floor size'] as $k=>$label) { $v=get_post_meta($id,'_nrpl_'.$k,true); if($v) $html.='<div class="nrpl-fact"><span class="nrpl-muted">'.esc_html($label).'</span><strong>'.esc_html($v).'</strong></div>'; }
        $html.='</div>'.wp_kses_post($content).'</div><aside><h3>Property location</h3><p>'.esc_html(get_post_meta($id,'_nrpl_location',true)).'</p>'; $map_location=get_post_meta($id,'_nrpl_location',true); if($map_location) { $map_url='https://www.google.com/maps?q='.rawurlencode($map_location).'&output=embed'; $html.='<iframe title="Property area map" loading="lazy" width="100%" height="260" style="border:0;border-radius:8px" src="'.esc_url($map_url).'" referrerpolicy="no-referrer-when-downgrade"></iframe>'; } $html.='<p><a class="nrpl-button" href="'.esc_url(get_post_meta($id,'_nrpl_source_url',true)).'" target="_blank" rel="noopener">View original DPG listing</a></p></aside></div></div>';
        return $html;
    }
    public function templates($template) {
        if (is_post_type_archive(self::CPT)) {
            $custom=plugin_dir_path(__FILE__).'archive-nr_property.php';
            if(file_exists($custom)) return $custom;
        }
        return $template;
    }
}
register_activation_hook(__FILE__, ['NR_Property_Listings','activate']);
register_deactivation_hook(__FILE__, ['NR_Property_Listings','deactivate']);
new NR_Property_Listings();
